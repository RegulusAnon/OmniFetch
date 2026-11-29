"""Fila em memória, entrega com token aleatório e expiração automática."""
from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from threading import Event, Lock, Thread
from typing import Any
import secrets
import shutil
import tempfile
import time
import zipfile

from app.config import Settings
from app.downloader import DownloadLimitError, download_one, total_size
from app.models import DownloadRequest


@dataclass
class Job:
    id: str
    token: str
    request: DownloadRequest
    directory: Path
    created_at: float = field(default_factory=time.time)
    status: str = "queued"
    stage: str = "queued"
    progress: float | None = None
    speed: float | None = None
    eta: int | None = None
    downloaded_bytes: int = 0
    total_bytes: int | None = None
    title: str = ""
    message: str = ""
    filename: str | None = None
    files: int = 0
    expires_at: float | None = None
    lock: Lock = field(default_factory=Lock, repr=False)

    def patch(self, **updates: Any) -> None:
        with self.lock:
            for name, value in updates.items():
                setattr(self, name, value)

    def snapshot(self) -> dict:
        with self.lock:
            result = {
                "id": self.id, "status": self.status, "stage": self.stage,
                "progress": self.progress, "speed": self.speed, "eta": self.eta,
                "downloaded_bytes": self.downloaded_bytes, "total_bytes": self.total_bytes,
                "title": self.title, "message": self.message, "filename": self.filename,
                "files": self.files, "created_at": self.created_at,
                "expires_at": self.expires_at,
            }
            if self.status == "ready":
                result["download_url"] = f"/api/jobs/{self.id}/file?token={self.token}"
            return result


def human_error(exc: Exception) -> str:
    if isinstance(exc, DownloadLimitError):
        return str(exc)
    msg = str(exc).lower()
    if any(k in msg for k in ("private", "login", "sign in", "authentication", "members only")):
        return "Conteúdo privado ou exige autenticação; este projeto não contorna logins."
    if any(k in msg for k in ("geo", "not available in your country", "region")):
        return "Conteúdo indisponível na sua região."
    if any(k in msg for k in ("drm", "protected content")):
        return "Conteúdo protegido por DRM; não é possível baixá-lo."
    if any(k in msg for k in ("unsupported url", "no suitable extractor", "unsupported url")):
        return "Nenhum extrator compatível foi encontrado para esta URL."
    if any(k in msg for k in ("http error 429", "too many requests")):
        return "A plataforma limitou as solicitações. Tente novamente mais tarde."
    if any(k in msg for k in ("http error 403", "forbidden")):
        return "A plataforma negou o acesso (HTTP 403)."
    if any(k in msg for k in ("http error 404", "not found")):
        return "O conteúdo não foi encontrado (HTTP 404)."
    return "Falha de extração ou download. O conteúdo pode estar indisponível ou o extrator desatualizado."


class JobManager:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.settings.download_root.mkdir(parents=True, exist_ok=True)
        self.jobs: dict[str, Job] = {}
        self.requests: dict[str, deque[float]] = defaultdict(deque)
        self.lock = Lock()
        self.pool = ThreadPoolExecutor(max_workers=settings.max_concurrent, thread_name_prefix="omnifetch")
        self.stop_event = Event()
        self.sweeper: Thread | None = None

    def start(self) -> None:
        if self.sweeper is None:
            # Past crashes/restarts have no in-memory job records. Remove only
            # our own stale directories (single-worker, exclusive temp root).
            for leftover in self.settings.download_root.glob("job-*"):
                if leftover.is_dir() and not leftover.is_symlink():
                    shutil.rmtree(leftover, ignore_errors=True)
            self.sweeper = Thread(target=self._sweep_loop, daemon=True, name="omnifetch-cleaner")
            self.sweeper.start()

    def close(self) -> None:
        self.stop_event.set()
        self.pool.shutdown(wait=False, cancel_futures=True)
        self.sweep()

    def create(self, request: DownloadRequest, client_key: str) -> Job:
        with self.lock:
            now = time.time()
            times = self.requests[client_key]
            while times and times[0] < now - 3600:
                times.popleft()
            if len(times) >= self.settings.requests_per_hour:
                raise ValueError("rate_limit")
            active = sum(j.status in {"queued", "running"} for j in self.jobs.values())
            if active >= self.settings.max_concurrent + self.settings.max_queued:
                raise ValueError("queue_full")
            times.append(now)
            directory = Path(tempfile.mkdtemp(prefix="job-", dir=str(self.settings.download_root)))
            job = Job(id=secrets.token_urlsafe(18), token=secrets.token_urlsafe(32), request=request, directory=directory)
            self.jobs[job.id] = job
            try:
                self.pool.submit(self._run, job)
            except Exception:
                self.jobs.pop(job.id, None)
                shutil.rmtree(directory, ignore_errors=True)
                raise
            return job

    def get(self, job_id: str) -> Job | None:
        with self.lock:
            job = self.jobs.get(job_id)
        if job and job.expires_at and time.time() > job.expires_at:
            return None
        return job

    def _run(self, job: Job) -> None:
        job.patch(status="running", stage="extracting")
        deadline = time.monotonic() + self.settings.max_job_seconds
        root = job.directory / "output"
        root.mkdir(exist_ok=True)
        try:
            for index, url in enumerate(job.request.urls, start=1):
                remaining = self.settings.max_total_bytes - total_size(root)
                if remaining <= 0:
                    raise DownloadLimitError("Tamanho máximo permitido excedido.")
                folder = root / f"link_{index:02d}"
                folder.mkdir()
                job.patch(stage="extracting", progress=None, title=f"Link {index}/{len(job.request.urls)}")

                def progress(update: dict) -> None:
                    update = dict(update)
                    update["downloaded_bytes"] = total_size(root)
                    job.patch(**update)

                download_one(
                    url, folder, job.request, progress, remaining, deadline,
                    self.settings.max_items_per_url, self.settings.gallery_fallback,
                )
                if not any(p.is_file() and not p.is_symlink() for p in folder.rglob("*")):
                    raise RuntimeError("Nenhum arquivo foi produzido pelo extrator.")
            files = sorted(p for p in root.rglob("*") if p.is_file() and not p.is_symlink()
                           and not p.name.endswith((".part", ".ytdl")))
            if not files:
                raise RuntimeError("Nenhum arquivo disponível.")
            if total_size(root) > self.settings.max_total_bytes:
                raise DownloadLimitError("Tamanho máximo permitido excedido.")
            job.patch(stage="packaging", progress=None, speed=None, eta=None)
            if len(files) == 1:
                output = files[0]
            else:
                output = job.directory / "omnifetch-downloads.zip"
                with zipfile.ZipFile(output, mode="w", compression=zipfile.ZIP_STORED, allowZip64=True) as archive:
                    for file in files:
                        archive.write(file, arcname=file.relative_to(root).as_posix())
            job.patch(
                status="ready", stage="ready", progress=100.0,
                filename=output.name, files=len(files),
                expires_at=time.time() + self.settings.file_ttl_seconds,
            )
        except Exception as exc:
            job.patch(
                status="failed", stage="failed", message=human_error(exc),
                progress=None, speed=None, eta=None,
                expires_at=time.time() + min(self.settings.file_ttl_seconds, 300),
            )

    def output_file(self, job: Job) -> Path | None:
        if job.status != "ready":
            return None
        root = job.directory
        if job.filename == "omnifetch-downloads.zip":
            file = root / job.filename
        else:
            files = [p for p in (root / "output").rglob("*") if p.is_file() and not p.is_symlink() and not p.name.endswith((".part", ".ytdl"))]
            if len(files) != 1:
                return None
            file = files[0]
        if not file.resolve().is_relative_to(root.resolve()) or not file.is_file():
            return None
        return file

    def _sweep_loop(self) -> None:
        while not self.stop_event.wait(15):
            self.sweep()

    def sweep(self) -> None:
        now = time.time()
        with self.lock:
            expired = [key for key, job in self.jobs.items() if job.expires_at and job.expires_at < now]
            jobs = [self.jobs.pop(key) for key in expired]
            for client in list(self.requests):
                times = self.requests[client]
                while times and times[0] < now - 3600:
                    times.popleft()
                if not times:
                    del self.requests[client]
        for job in jobs:
            shutil.rmtree(job.directory, ignore_errors=True)
