# OmniFetch — Universal Media Downloader

**Open-source · Python · FastAPI · yt-dlp + gallery-dl · CLI · Docker · PT/EN**

**Powered by Pantheon Team**

OmniFetch is a self-hosted media downloader with a responsive web UI, automatic source recognition, selectable video quality, audio extraction, multiple URL support, playlists, subtitles, progress reporting, time-limited file delivery, and a command-line interface.

> **Use only for your own media or content you have permission to download.** You are responsible for complying with copyright law, privacy rights, and each website's terms of service. The tool **does not circumvent DRM, logins, paywalls or geoblocks**. Adults 18+ only for adult content (checkbox in the UI and `--adult` in the CLI; **self-attestation is not age verification**).

## Features

| Feature | Details |
| --- | --- |
| Web interface | Responsive, English and Portuguese, no JS framework/build step |
| CLI | `python -m app.cli URL --quality 720` |
| Supported sites | Wherever the installed yt-dlp or gallery-dl extractor supports the URL |
| Popular sites | YouTube, Facebook, Instagram, X/Twitter, TikTok, Reddit, Twitch, Vimeo, Dailymotion, Pornhub, Xvideos, XNXX, and others, subject to extractor availability |
| Formats | Best available, 1080p, 720p, 480p, MP3, M4A; MP4 when compatible |
| Collections | Multiple links, playlists/collections; multiple files packaged as ZIP |
| Subtitles | Download available standard subtitles; may not exist for every video |
| Progress | Live polling (~1 second), bytes, percentage when the extractor provides totals |
| Large files | Streams directly from disk using an HTTP download endpoint; no browser-side Blob buffering; HTTP range support through Starlette FileResponse |
| Files | Temporary per-job directory; automatic cleanup after expiration; **CLI output is local and permanent** |
| Protection | Optional shared access token, per-IP rate limit, bounded job queue, size and duration limits, URL validation, short-lived unpredictable file links |

**Important compatibility note:** The application does not guarantee every site or every video; support changes as websites update their defenses. Some posts, livestreams, age-restricted videos, geo-restricted/private videos, sites requiring JavaScript, protected content, and authenticated pages will not work. `gallery-dl` is a best-effort fallback for ordinary media/collections; MP3/M4A extraction requires yt-dlp and FFmpeg.

## Quick start / Instalação local

**Prerequisites:** Python **3.11+**, `pip`, **FFmpeg** and FFprobe on `PATH` (`ffmpeg -version` to check), plus **Deno 2.3+ (recommended) or Node.js 22+** for full YouTube support (`deno --version` / `node --version`). The `yt-dlp[default]` dependency installs the required EJS component. Docker already includes a compatible Node.js runtime. See [yt-dlp EJS instructions](https://github.com/yt-dlp/yt-dlp/wiki/EJS).

### Linux / macOS

```bash
git clone https://github.com/SEU-USUARIO/OmniFetch.git
cd OmniFetch
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

For FFmpeg: Debian/Ubuntu `sudo apt install ffmpeg`; macOS with Homebrew `brew install ffmpeg`. For JavaScript support, install a compatible Deno release (recommended) or Node.js 22+ from their official installation guides. **The GitHub URL above is an example:** replace `SEU-USUARIO` after publishing the repository.

### Windows (PowerShell)

```powershell
# Download and extract OmniFetch.zip, then open PowerShell in the OmniFetch folder
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Install FFmpeg via Winget (`winget install Gyan.FFmpeg`) or from a trusted distribution. For full YouTube support, install Node.js 22+ (e.g. current LTS), then reopen PowerShell and check `ffmpeg -version` and `node --version`.

Open **http://127.0.0.1:8000**. Paste URLs (one per line), select a format, choose playlist/subtitles if desired and start. The resulting file download button is available until the configured TTL expires.

### CLI / Linha de comando

```bash
# Single video / vídeo único
python -m app.cli "https://example.com/video" --quality best

# 720p and subtitles / 720p e legendas
python -m app.cli "https://example.com/video" --quality 720 --subtitles

# Audio MP3 / apenas áudio
python -m app.cli "https://example.com/video" --quality mp3 --output my-audio

# Entire playlist (capped) / playlist com limite de itens
python -m app.cli "https://example.com/playlist" --playlist

# Multiple URLs from file / múltiplas URLs por arquivo
python -m app.cli --list links.txt --quality m4a

# Adult content: explicit declaration of age 18+
python -m app.cli "https://example.com/video" --adult
```

> CLI downloads remain in your chosen `--output` directory (default `downloads/`); unlike the web app they are **not automatically deleted**. Some sites may require additional runtime dependencies, external cookies or subscriptions; this project intentionally does not implement login or DRM bypass.

## Docker Compose / Implantação com Docker

```bash
cp .env.example .env
# Edit .env: set APP_ACCESS_TOKEN to a unique, random secret
# Example secret generator: python -c "import secrets; print(secrets.token_urlsafe(32))"
docker compose up --build -d
docker compose logs -f
```

Open **http://127.0.0.1:8000** and enter your configured token in the field displayed by the UI.

Compose intentionally publishes **only on `127.0.0.1`**, not the public internet. The container does **not** mount persistent volumes. The server removes expired job directories and deletes leftover job directories on startup after a restart/crash (requires exclusive use of `APP_TEMP_DIR`). Files still occupy container storage while a job is active and until expiration. The Docker image includes FFmpeg and Node.js 24 for YouTube challenge processing, and runs as a non-root user.

### Public deploy warning (read before exposing!)

**Do not expose the app as-is on a publicly reachable internet port.** `APP_ACCESS_TOKEN` is a basic shared token, not full user account isolation. The URL validator checks the initial hostname and resolves its DNS addresses; **it cannot reliably prevent SSRF via extractor redirects, nested manifests, or DNS rebinding**. The app fetches arbitrary remote sites by design. For internet-facing deployments, put it behind HTTPS and a properly configured **authenticating reverse proxy**, isolate it in a container/VM, block outbound private/link-local/metadata networks via an **egress firewall**, set bandwidth/disk quotas, prevent access to internal services, and use centralized per-client rate limits. Keep **one Uvicorn worker**: the in-memory queue and state are not shared across processes. Do not use this project on shared production infrastructure without a thorough security review.

For a private machine on your LAN, consider an SSH tunnel or VPN rather than opening a port. HTTP alone must never be used to transmit access tokens over the public internet.

## Environment variables / Configuração

| Variable | Default | Purpose |
| --- | --- | --- |
| `APP_ACCESS_TOKEN` | empty | Local use without authentication; **set before remote exposure** |
| `APP_TEMP_DIR` | OS temp folder `/omnifetch` | Job output location on the server |
| `APP_FILE_TTL` | `1800` | Seconds to retain ready files (30 minutes) |
| `APP_MAX_MB` | `2048` | Maximum total downloaded bytes per job in MB |
| `APP_MAX_WORKERS` | `2` | Parallel download workers |
| `APP_MAX_QUEUED` | `8` | Additional pending jobs |
| `APP_MAX_LINKS` | `10` | URLs in one task |
| `APP_MAX_ITEMS` | `50` | Playlist/collection item limit per URL |
| `APP_JOB_TIMEOUT` | `7200` | Timeout per job in seconds (hooks/subprocess polling) |
| `APP_RATE_PER_HOUR` | `12` | Jobs per hour per peer IP address |
| `APP_GALLERY_FALLBACK` | `true` | Fallback to gallery-dl for non-audio links |

Maximum file size is checked during progress; some downloads have no reliable size metadata until transfer begins, and conversion/ZIP assembly needs extra temporary disk space. If the extractor cannot report progress, the UI shows an indeterminate state. A browser-reloaded session can recover its recent task identifiers using `sessionStorage` (not a permanent server database). No permanent server storage is provided.

## Project structure

```text
OmniFetch/
├── app/
│   ├── main.py            # FastAPI routes / rotas
│   ├── jobs.py            # Job manager, TTL, ZIP, rate limit
│   ├── downloader.py      # yt-dlp + gallery-dl engines
│   ├── security.py        # URL validation, platform labels, 18+ flag
│   ├── config.py          # Environment configuration
│   ├── models.py          # Pydantic models
│   ├── cli.py             # Independent command-line interface
│   └── static/
│       ├── index.html
│       ├── style.css
│       └── app.js
├── tests/
├── .github/workflows/ci.yml
├── requirements.txt
├── requirements-dev.txt
├── Dockerfile
├── docker-compose.yml
├── .env.example
├── .gitignore
└── LICENSE
```

## API

- `GET /api/health` — basic health check.
- `GET /api/config` — public UI configuration, no secret values.
- `POST /api/jobs` — create a download; `X-Access-Token` header required if configured.
- `GET /api/jobs/{id}` — retrieve progress/status; same header.
- `GET /api/jobs/{id}/file?token=<random>` — stream file; random, job-bound token until expiration.

Example (with auth configured):

```bash
curl -X POST http://127.0.0.1:8000/api/jobs \
  -H "X-Access-Token: YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"urls":["https://example.com/video"],"quality":"720","playlist":false,"subtitles":false,"adult_confirmed":false}'
```

Use the returned ID with `GET /api/jobs/{id}` to poll progress; follow the `download_url` once status is `ready`. Progress is reported per currently downloaded media item where supported, and file bytes show aggregate disk usage. Links with multiple files return a ZIP. The server does not store a permanent download history.

## Tests & maintenance

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m compileall -q app
# Keep extractors updated:
python -m pip install -U yt-dlp gallery-dl
```

The test suite uses mocked extractor outputs for reproducible core checks; it does **not** assert availability of any live third-party media platform. GitHub Actions runs unit/API tests for Python 3.11–3.13. Changes to live extractors, source-specific behavior, and public security need manual integration checks.

## Publish on GitHub / Publicar no GitHub

1. Create a new **empty** public repository called `OmniFetch` on [github.com/new](https://github.com/new). Do not add a second README or license on GitHub.
2. In a terminal opened inside the extracted project folder, run:

```bash
git init
git add .
git commit -m "Initial release of OmniFetch"
git branch -M main
git remote add origin https://github.com/SEU-USUARIO/OmniFetch.git
git push -u origin main
```

3. Replace `SEU-USUARIO` with your GitHub username (or use an SSH remote). If authentication is required, use a supported GitHub authentication flow or Git Credential Manager; do not paste secrets into the repo. Review the GitHub Actions run after the push.
4. Add screenshots, issues, contributing guidelines, releases and branch protections as the project evolves. Keep `.env` and downloaded media out of version control.

## Contributing

PRs and issues are welcome. Keep changes modular, include tests when feasible, avoid adding credentials/cookies to logs, preserve the PT/EN UI, and disclose security concerns privately to maintainers. Do not submit copyrighted content to the repository.

## License

The application is MIT-licensed. **yt-dlp, gallery-dl, FFmpeg and their dependencies are separate upstream projects** with their own licenses; using or distributing binaries/packages must comply with their respective terms.

---

**Resumo em português:** execute `pip install -r requirements.txt` e `uvicorn app.main:app --host 127.0.0.1 --port 8000`, ou use `docker compose up --build -d` após configurar `.env`. Instale FFmpeg. Escolha vídeo/áudio, cole links e baixe os arquivos. Para conteúdo adulto, confirme 18+. Os arquivos do servidor expiram; os arquivos criados pela CLI ficam no seu computador. Nunca publique a instância sem autenticação e isolamento de rede. Respeite direitos autorais e termos de serviço.
