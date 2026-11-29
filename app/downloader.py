"""Mecanismo compartilhado pela interface web e pela CLI."""
from pathlib import Path
from typing import Callable
import subprocess
import shutil
import sys
import tempfile
import time

import yt_dlp
from yt_dlp.utils import DownloadError

from app.models import DownloadRequest


class DownloadLimitError(RuntimeError):
    """Limite de tamanho ou tempo ultrapassado."""


Progress = Callable[[dict], None]


class QuietLogger:
    def debug(self, msg):  # noqa: ANN001
        pass

    def info(self, msg):
        pass

    def warning(self, msg):
        pass

    def error(self, msg):
        pass


def total_size(folder: Path) -> int:
    return sum(p.stat().st_size for p in folder.rglob("*") if p.is_file() and not p.is_symlink())


def _format_for(quality: str) -> str:
    if quality in {"mp3", "m4a"}:
        return "bestaudio/best"
    if quality == "best":
        return "bv*+ba/best"
    return f"bv*[height<={quality}]+ba/b[height<={quality}]/best"


def download_with_ytdlp(
    url: str, folder: Path, request: DownloadRequest, progress: Progress,
    max_bytes: int, deadline: float, max_items: int,
) -> None:
    def hook(data: dict) -> None:
        if time.monotonic() > deadline:
            raise DownloadLimitError("Tempo máximo de execução excedido.")
        if total_size(folder) > max_bytes:
            raise DownloadLimitError("Tamanho máximo permitido excedido.")
        if data.get("status") == "downloading":
            downloaded = data.get("downloaded_bytes", 0) or 0
            total = data.get("total_bytes") or data.get("total_bytes_estimate")
            progress({
                "stage": "downloading", "progress": round(downloaded / total * 100, 1) if total else None,
                "downloaded_bytes": downloaded, "total_bytes": total,
                "speed": data.get("speed"), "eta": data.get("eta"),
                "title": (data.get("info_dict") or {}).get("title", ""),
            })
        elif data.get("status") == "finished":
            progress({"stage": "processing", "progress": None, "speed": None, "eta": None})

    options = {
        "format": _format_for(request.quality),
        "outtmpl": str(folder / "%(title).120s-%(id)s.%(ext)s"),
        "restrictfilenames": True,
        "windowsfilenames": True,
        "noplaylist": not request.playlist,
        "playlist_items": f"1:{max_items}" if request.playlist else "1",
        "merge_output_format": "mp4",
        "format_sort": ["res", "ext:mp4:m4a"],
        "writesubtitles": request.subtitles,
        "writeautomaticsub": False,
        "subtitleslangs": ["all"] if request.subtitles else [],
        "subtitlesformat": "vtt/srt/best",
        "max_filesize": max_bytes,
        "socket_timeout": 25,
        "retries": 2,
        "fragment_retries": 2,
        "cachedir": False,
        "logger": QuietLogger(),
        "quiet": True,
        "no_warnings": True,
        "progress_hooks": [hook],
    }
    # Recent yt-dlp releases need an external JS runtime for full YouTube support.
    # Deno is preferred upstream; Node 22+ is included in our Docker image.
    if shutil.which("deno"):
        options["js_runtimes"] = {"deno": {}}
    elif shutil.which("node"):
        options["js_runtimes"] = {"node": {}}
    if request.quality in {"mp3", "m4a"}:
        options["postprocessors"] = [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": request.quality,
            "preferredquality": "192" if request.quality == "mp3" else "0",
        }]
    with yt_dlp.YoutubeDL(options) as ydl:
        code = ydl.download([url])
        if code:
            raise DownloadError(f"yt-dlp retornou erro {code}.")
    if total_size(folder) > max_bytes:
        raise DownloadLimitError("Tamanho máximo permitido excedido.")


def download_with_gallery(
    url: str, folder: Path, progress: Progress,
    max_bytes: int, deadline: float, max_items: int,
) -> None:
    progress({"stage": "gallery", "progress": None, "speed": None, "eta": None})
    args = [
        sys.executable, "-m", "gallery_dl", "--config-ignore", "--no-input",
        "--directory", str(folder), "--restrict-filenames", "windows",
        "--range", f"1-{max_items}", "--filesize-max", str(max_bytes),
        "--http-timeout", "25", "--retries", "2", url,
    ]
    with tempfile.TemporaryFile(mode="w+t", encoding="utf-8") as output:
        process = subprocess.Popen(
            args, cwd=str(folder), stdin=subprocess.DEVNULL,
            stdout=output, stderr=subprocess.STDOUT,
        )
        try:
            while process.poll() is None:
                if time.monotonic() > deadline:
                    raise DownloadLimitError("Tempo máximo de execução excedido.")
                size = total_size(folder)
                if size > max_bytes:
                    raise DownloadLimitError("Tamanho máximo permitido excedido.")
                progress({"stage": "gallery", "downloaded_bytes": size, "progress": None})
                time.sleep(0.5)
        except BaseException:
            process.kill()
            process.wait(timeout=10)
            raise
        if process.returncode:
            output.seek(0)
            detail = output.read()[-400:]
            raise RuntimeError(f"gallery-dl falhou (código {process.returncode}). {detail}")
    if total_size(folder) > max_bytes:
        raise DownloadLimitError("Tamanho máximo permitido excedido.")


def download_one(
    url: str, folder: Path, request: DownloadRequest, progress: Progress,
    max_bytes: int, deadline: float, max_items: int, gallery_fallback: bool,
) -> None:
    """Tenta yt-dlp e, quando apropriado e sem arquivos completos, gallery-dl."""
    try:
        download_with_ytdlp(url, folder, request, progress, max_bytes, deadline, max_items)
        return
    except DownloadLimitError:
        raise
    except Exception as exc:
        if not gallery_fallback or request.quality in {"mp3", "m4a"}:
            raise RuntimeError(f"yt-dlp: {exc}") from exc
        completed = [p for p in folder.rglob("*") if p.is_file() and not p.name.endswith((".part", ".ytdl"))]
        if completed:
            raise RuntimeError(f"yt-dlp: {exc}") from exc
        for p in folder.rglob("*"):
            if p.is_file():
                p.unlink(missing_ok=True)
        try:
            download_with_gallery(url, folder, progress, max_bytes, deadline, max_items)
        except DownloadLimitError:
            raise
        except Exception as gallery_exc:
            raise RuntimeError(f"yt-dlp: {exc}; gallery-dl: {gallery_exc}") from gallery_exc
