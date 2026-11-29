"""Configuração por variáveis de ambiente, com limites conservadores."""
from dataclasses import dataclass
from pathlib import Path
import os
import tempfile


def _integer(name: str, default: int, low: int, high: int) -> int:
    value = int(os.getenv(name, str(default)))
    if not low <= value <= high:
        raise ValueError(f"{name} deve estar entre {low} e {high}")
    return value


@dataclass(frozen=True)
class Settings:
    access_token: str
    download_root: Path
    file_ttl_seconds: int
    max_concurrent: int
    max_queued: int
    max_links: int
    max_items_per_url: int
    max_total_bytes: int
    max_job_seconds: int
    requests_per_hour: int
    gallery_fallback: bool

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            access_token=os.getenv("APP_ACCESS_TOKEN", ""),
            download_root=Path(os.getenv("APP_TEMP_DIR", str(Path(tempfile.gettempdir()) / "omnifetch"))).resolve(),
            file_ttl_seconds=_integer("APP_FILE_TTL", 1800, 60, 86400),
            max_concurrent=_integer("APP_MAX_WORKERS", 2, 1, 8),
            max_queued=_integer("APP_MAX_QUEUED", 8, 1, 64),
            max_links=_integer("APP_MAX_LINKS", 10, 1, 30),
            max_items_per_url=_integer("APP_MAX_ITEMS", 50, 1, 200),
            max_total_bytes=_integer("APP_MAX_MB", 2048, 20, 51200) * 1024 * 1024,
            max_job_seconds=_integer("APP_JOB_TIMEOUT", 7200, 60, 86400),
            requests_per_hour=_integer("APP_RATE_PER_HOUR", 12, 1, 1000),
            gallery_fallback=os.getenv("APP_GALLERY_FALLBACK", "true").lower() in {"1", "yes", "true", "on"},
        )
