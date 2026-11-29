"""API FastAPI para frontend estático. Execute somente com UM worker."""
from contextlib import asynccontextmanager
from pathlib import Path
import secrets

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import Settings
from app.jobs import JobManager
from app.models import DownloadRequest
from app.security import is_adult, platform, validate_public_url

settings = Settings.from_env()
manager = JobManager(settings)


@asynccontextmanager
async def lifespan(_: FastAPI):
    manager.start()
    yield
    manager.close()


app = FastAPI(title="OmniFetch", version="1.0.0", lifespan=lifespan, docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=Path(__file__).parent / "static"), name="static")


def require_auth(x_access_token: str | None = Header(default=None)) -> None:
    if settings.access_token and not secrets.compare_digest(x_access_token or "", settings.access_token):
        raise HTTPException(status_code=401, detail="Token de acesso inválido.")


@app.get("/", include_in_schema=False)
def homepage() -> FileResponse:
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/config")
def config():
    return {"auth_required": bool(settings.access_token), "max_links": settings.max_links,
            "max_mb": settings.max_total_bytes // (1024 * 1024),
            "file_ttl": settings.file_ttl_seconds}


@app.get("/api/health")
def health():
    return {"ok": True}


@app.post("/api/jobs", dependencies=[Depends(require_auth)], status_code=202)
def create_job(payload: DownloadRequest, request: Request):
    if len(payload.urls) > settings.max_links:
        raise HTTPException(422, detail=f"Máximo de {settings.max_links} links por solicitação.")
    platforms = []
    for url in payload.urls:
        try:
            host = validate_public_url(url)
        except ValueError as exc:
            raise HTTPException(422, detail=str(exc)) from exc
        if is_adult(host) and not payload.adult_confirmed:
            raise HTTPException(422, detail="Confirme que você tem 18 anos ou mais para conteúdo adulto.")
        platforms.append(platform(host))
    try:
        job = manager.create(payload, client_key=request.client.host if request.client else "unknown")
    except ValueError as exc:
        if str(exc) == "rate_limit":
            raise HTTPException(429, detail="Limite por hora excedido. Tente mais tarde.") from exc
        raise HTTPException(503, detail="Fila cheia. Tente novamente mais tarde.") from exc
    return {**job.snapshot(), "platforms": platforms}


@app.get("/api/jobs/{job_id}", dependencies=[Depends(require_auth)])
def get_job(job_id: str):
    job = manager.get(job_id)
    if job is None:
        raise HTTPException(404, detail="Tarefa não encontrada ou expirada.")
    return job.snapshot()


@app.get("/api/jobs/{job_id}/file")
def get_file(job_id: str, token: str = Query(min_length=20)):
    job = manager.get(job_id)
    if job is None or not secrets.compare_digest(job.token, token):
        raise HTTPException(404, detail="Download expirado ou inválido.")
    file = manager.output_file(job)
    if file is None:
        raise HTTPException(404, detail="Arquivo não disponível.")
    response = FileResponse(file, filename=file.name, media_type="application/octet-stream")
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@app.exception_handler(500)
async def internal_error(_: Request, __: Exception):
    return JSONResponse({"detail": "Erro interno ao executar a solicitação."}, status_code=500)
