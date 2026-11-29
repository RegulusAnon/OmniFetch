# Contributing to OmniFetch

Thanks for helping improve OmniFetch. Open a GitHub issue before starting larger architectural changes, and reference the issue in your pull request.

1. Fork the project, create a focused branch, and keep commits easy to review.
2. Use Python 3.11+, follow existing FastAPI/Pydantic conventions, and keep the UI framework-free.
3. Add or adjust unit tests for features or bug fixes. Run `python -m pytest -q` and `python -m compileall -q app`.
4. Update both Portuguese and English strings when editing the UI.
5. Do not commit tokens, cookies, user content, logs, private data, or downloaded media.
6. If reporting an exploitable security bug, avoid public proof-of-concept disclosure until it can be fixed; contact repository maintainers privately.

New extractors normally belong upstream in yt-dlp or gallery-dl instead of being duplicated here. Please follow applicable rights, copyright, and terms of service.
