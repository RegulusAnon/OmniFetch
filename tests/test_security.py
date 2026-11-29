import pytest
from app import security


def test_known_platforms():
    assert security.platform("m.youtube.com") == "YouTube"
    assert security.platform("notyoutube.com") == "notyoutube.com"
    assert security.is_adult("www.xvideos.com")
    assert not security.is_adult("fakepornhub.com")


@pytest.mark.parametrize("url", ["file:///etc/passwd", "javascript:alert(1)", "http://localhost/private", "http://user:password@site.com/video", "http://site.com:8080/"])
def test_invalid_urls(url):
    with pytest.raises(ValueError):
        security.validate_public_url(url)


def test_public_dns(monkeypatch):
    monkeypatch.setattr(security.socket, "getaddrinfo", lambda *a, **k: [(2, 1, 6, "", ("8.8.8.8", 80))])
    assert security.validate_public_url("https://example.com/video") == "example.com"


def test_private_dns_blocked(monkeypatch):
    monkeypatch.setattr(security.socket, "getaddrinfo", lambda *a, **k: [(2, 1, 6, "", ("10.2.3.4", 80))])
    with pytest.raises(ValueError, match="internos"):
        security.validate_public_url("https://example.com/video")
