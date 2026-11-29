from pathlib import Path
import time
from app import downloader
from app.models import DownloadRequest


def test_quality_selection():
    assert "720" in downloader._format_for("720")
    assert downloader._format_for("mp3") == "bestaudio/best"


def test_ytdlp_hook_and_output(monkeypatch, tmp_path: Path):
    options = {}
    class FakeYDL:
        def __init__(self, opts):
            options.update(opts)
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def download(self, urls):
            (tmp_path / "video.mp4").write_bytes(b"video")
            options["progress_hooks"][0]({"status": "downloading", "downloaded_bytes": 5, "total_bytes": 5})
            options["progress_hooks"][0]({"status": "finished"})
            return 0
    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", FakeYDL)
    updates = []
    downloader.download_with_ytdlp(
        "https://example.com/v", tmp_path, DownloadRequest(urls=["https://example.com/v"], quality="720", subtitles=True),
        updates.append, 1000, time.monotonic()+30, 10,
    )
    assert options["writesubtitles"]
    assert "720" in options["format"]
    assert any(x.get("progress") == 100 for x in updates)
    assert downloader.total_size(tmp_path) == 5
