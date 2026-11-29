"""CLI offline: python -m app.cli URL [URL...] --quality 720"""
import argparse
from pathlib import Path
import sys
import time

from app.config import Settings
from app.downloader import DownloadLimitError, download_one, total_size
from app.models import DownloadRequest
from app.security import is_adult, validate_public_url


def main() -> int:
    parser = argparse.ArgumentParser(description="OmniFetch CLI — download pessoal de mídia")
    parser.add_argument("urls", nargs="*", help="URLs HTTP(S)")
    parser.add_argument("--list", type=Path, help="Arquivo texto com uma URL por linha")
    parser.add_argument("--quality", choices=["best", "1080", "720", "480", "mp3", "m4a"], default="best")
    parser.add_argument("--playlist", action="store_true")
    parser.add_argument("--subtitles", action="store_true")
    parser.add_argument("--adult", action="store_true", help="Declaro ter 18 anos ou mais")
    parser.add_argument("--output", type=Path, default=Path("downloads"))
    args = parser.parse_args()
    urls = list(args.urls)
    if args.list:
        urls.extend(line.strip() for line in args.list.read_text(encoding="utf-8").splitlines()
                    if line.strip() and not line.startswith("#"))
    settings = Settings.from_env()
    if not urls or len(urls) > settings.max_links:
        parser.error(f"Forneça entre 1 e {settings.max_links} URLs.")
    try:
        for url in urls:
            host = validate_public_url(url)
            if is_adult(host) and not args.adult:
                parser.error("Conteúdo adulto requer --adult (18+).")
    except ValueError as exc:
        parser.error(str(exc))
    req = DownloadRequest(
        urls=urls, quality=args.quality, playlist=args.playlist,
        subtitles=args.subtitles, adult_confirmed=args.adult,
    )
    folder = args.output.expanduser().resolve()
    folder.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + settings.max_job_seconds

    def progress(info: dict) -> None:
        state = info.get("stage", "...")
        pct = info.get("progress")
        label = f"{pct:.1f}%" if pct is not None else "..."
        print(f"\r{state}: {label}     ", end="", flush=True)

    try:
        for index, url in enumerate(urls, 1):
            print(f"\n[{index}/{len(urls)}] {url}")
            # URL em pasta separada evita colisão de nomes.
            destination = folder / f"link_{index:02d}"
            destination.mkdir(exist_ok=True)
            download_one(url, destination, req, progress,
                         settings.max_total_bytes - total_size(folder), deadline,
                         settings.max_items_per_url, settings.gallery_fallback)
        print(f"\nConcluído: {folder}")
        return 0
    except (RuntimeError, DownloadLimitError, OSError) as exc:
        print(f"\nErro: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
