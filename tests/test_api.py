import time
from fastapi.testclient import TestClient
from app import jobs, main


def test_complete_job(monkeypatch):
    monkeypatch.setattr(main, "validate_public_url", lambda url: "example.com")
    def fake_download(url, folder, request, callback, max_bytes, deadline, max_items, fallback):
        (folder / "mock.mp4").write_bytes(b"test-media")
        callback({"stage": "downloading", "progress": 100.0})
    monkeypatch.setattr(jobs, "download_one", fake_download)
    with TestClient(main.app) as client:
        r = client.post("/api/jobs", json={"urls": ["https://example.com/video"]})
        assert r.status_code == 202, r.text
        job_id = r.json()["id"]
        response = None
        for _ in range(70):
            response = client.get(f"/api/jobs/{job_id}")
            if response.json()["status"] != "queued" and response.json()["status"] != "running":
                break
            time.sleep(.01)
        assert response.json()["status"] == "ready", response.json()
        assert response.json()["files"] == 1
        bad = client.get(f"/api/jobs/{job_id}/file?token={'0'*30}")
        assert bad.status_code == 404
        file = client.get(response.json()["download_url"])
        assert file.status_code == 200
        assert file.content == b"test-media"
