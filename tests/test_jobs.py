from pathlib import Path
from dataclasses import replace
import time
import zipfile

import pytest
from app import jobs
from app.config import Settings
from app.models import DownloadRequest


def settings_for(tmp_path: Path) -> Settings:
    return Settings(
        access_token="", download_root=tmp_path,
        file_ttl_seconds=60, max_concurrent=1, max_queued=2,
        max_links=10, max_items_per_url=10, max_total_bytes=1_000_000,
        max_job_seconds=60, requests_per_hour=2, gallery_fallback=False,
    )


def test_zip_for_multiple_files(monkeypatch, tmp_path):
    def fake_download(url, folder, request, progress, max_bytes, deadline, max_items, gallery_fallback):
        (folder / "video.mp4").write_bytes(url.encode())
    monkeypatch.setattr(jobs, "download_one", fake_download)
    manager = jobs.JobManager(settings_for(tmp_path))
    request = DownloadRequest(urls=["https://a.example/x", "https://b.example/y"])
    job = manager.create(request, "client")
    for _ in range(100):
        if job.status == "ready":
            break
        time.sleep(.01)
    assert job.status == "ready"
    assert job.files == 2
    assert manager.output_file(job).suffix == ".zip"
    with zipfile.ZipFile(manager.output_file(job)) as archive:
        assert len(archive.namelist()) == 2
    job.patch(expires_at=time.time() - 1)
    manager.sweep()
    assert not job.directory.exists()
    manager.close()


def test_rate_limit(monkeypatch, tmp_path):
    monkeypatch.setattr(jobs, "download_one", lambda *args, **kw: None)
    manager = jobs.JobManager(settings_for(tmp_path))
    req = DownloadRequest(urls=["https://example.com/video"])
    manager.create(req, "same-ip")
    manager.create(req, "same-ip")
    with pytest.raises(ValueError, match="rate_limit"):
        manager.create(req, "same-ip")
    manager.close()
