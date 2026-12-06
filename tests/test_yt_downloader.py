"""Unit and smoke tests for yt-downloader."""

from __future__ import annotations

from fastapi.testclient import TestClient

from yt_downloader.api import normalize_channel_urls
from yt_downloader.config import format_views, parse_item_selection, sanitize_filename
from yt_downloader.downloader import build_format_spec
from yt_downloader.web.app import app


def test_normalize_channel_urls() -> None:
    k1, t1 = normalize_channel_urls("https://www.youtube.com/@EnglishWithEvie", tab="all")
    assert k1 == "channel"
    assert [u for u, _ in t1] == [
        "https://www.youtube.com/@EnglishWithEvie/videos",
        "https://www.youtube.com/@EnglishWithEvie/shorts",
    ]

    k2, t2 = normalize_channel_urls("https://www.youtube.com/@EnglishWithEvie/videos", tab="videos")
    assert k2 == "channel"
    assert len(t2) == 1

    k3, _ = normalize_channel_urls("https://www.youtube.com/playlist?list=PL123456")
    assert k3 == "playlist"

    k4, _ = normalize_channel_urls("https://www.youtube.com/watch?v=YgFpHp9D07Q")
    assert k4 == "video"


def test_build_format_spec() -> None:
    assert "height<=1080" in build_format_spec("1080p", "mp4")
    assert "bestaudio" in build_format_spec("1080p", "mp3")
    assert "height<=" not in build_format_spec("best", "mp4")


def test_helpers() -> None:
    assert sanitize_filename('How to speak? <100%> "English"') == "How to speak_ _100%_ _English_"
    assert parse_item_selection("1-3,5,10-12", 15) == [1, 2, 3, 5, 10, 11, 12]
    assert format_views(1_250_000) == "1.2M"
    assert format_views(45_300) == "45.3K"


def test_web_app_smoke() -> None:
    client = TestClient(app)
    r1 = client.get("/")
    assert r1.status_code == 200
    assert "yt-downloader" in r1.text

    r2 = client.get("/api/downloads")
    assert r2.status_code == 200
    assert "tasks" in r2.json()
