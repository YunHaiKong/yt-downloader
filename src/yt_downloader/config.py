"""Configuration, constants, and filename/selection helpers for yt-downloader."""

from __future__ import annotations

import re
import shutil
from pathlib import Path

QUALITY_OPTIONS: dict[str, int | None] = {
    "best": None,
    "4k": 2160,
    "1440p": 1440,
    "1080p": 1080,
    "720p": 720,
    "480p": 480,
    "360p": 360,
}

FORMAT_OPTIONS: tuple[str, ...] = ("mp4", "mkv", "webm", "m4a", "mp3")

SUBTITLE_MODES: dict[str, list[str]] = {
    "en+zh": ["en", "zh-Hans"],
    "en": ["en"],
    "zh": ["zh-Hans"],
    "none": [],
}

_ILLEGAL_WIN_CHARS_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_WHITESPACE_RE = re.compile(r"\s+")


def get_ffmpeg_path() -> str:
    """Locate ffmpeg executable from PATH or imageio-ffmpeg."""
    system_ffmpeg = shutil.which("ffmpeg")
    if system_ffmpeg:
        return system_ffmpeg
    try:
        import imageio_ffmpeg

        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe:
            return exe
    except Exception as exc:
        raise RuntimeError("FFmpeg not found. Please install ffmpeg or imageio-ffmpeg.") from exc
    raise RuntimeError("FFmpeg not found. Please install ffmpeg or imageio-ffmpeg.")


def sanitize_filename(name: str, max_len: int = 130) -> str:
    """Sanitize a string for safe cross-platform / Windows filenames."""
    cleaned = _ILLEGAL_WIN_CHARS_RE.sub("_", name or "")
    cleaned = _WHITESPACE_RE.sub(" ", cleaned).strip()
    cleaned = cleaned.rstrip(". ")
    if len(cleaned) > max_len:
        cleaned = cleaned[:max_len].rstrip(". ")
    return cleaned or "untitled"


def parse_item_selection(expr: str, total: int) -> list[int]:
    """Parse 1-based item range expression like '1-5,8,12-15' into sorted unique indices."""
    if total <= 0:
        return []
    expr = (expr or "").strip()
    if not expr or expr.lower() == "all":
        return list(range(1, total + 1))

    selected: set[int] = set()
    for part in expr.split(","):
        token = part.strip()
        if not token:
            continue
        if "-" in token:
            pieces = token.split("-", 1)
            try:
                start = int(pieces[0].strip())
                end = int(pieces[1].strip())
            except ValueError as exc:
                raise ValueError(f"Invalid range token: {token!r}") from exc
            if start > end:
                start, end = end, start
            for idx in range(max(1, start), min(total, end) + 1):
                selected.add(idx)
        else:
            try:
                idx = int(token)
            except ValueError as exc:
                raise ValueError(f"Invalid index token: {token!r}") from exc
            if 1 <= idx <= total:
                selected.add(idx)
    return sorted(selected)


def format_views(count: int) -> str:
    """Format view count into readable compact string (e.g. 1.2M, 45.3K)."""
    if count >= 1_000_000:
        return f"{count / 1_000_000:.1f}M"
    if count >= 1_000:
        return f"{count / 1_000:.1f}K"
    return str(max(0, count))
