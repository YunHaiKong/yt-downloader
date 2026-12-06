"""YouTube channel, playlist, and single-video parser using yt-dlp."""

from __future__ import annotations

import re
import urllib.parse
from dataclasses import dataclass, field
from typing import Any

import yt_dlp

_CHANNEL_RE = re.compile(
    r"^(https?://(?:www\.|m\.)?youtube\.com/(?:@[^/?#]+|channel/[^/?#]+|c/[^/?#]+|user/[^/?#]+))",
    re.IGNORECASE,
)


@dataclass(slots=True)
class VideoItem:
    index: int
    video_id: str
    title: str
    url: str
    duration: int
    view_count: int
    kind: str  # "video" or "short"
    channel: str = ""
    upload_date: str = ""
    thumbnail: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "video_id": self.video_id,
            "title": self.title,
            "url": self.url,
            "duration": self.duration,
            "view_count": self.view_count,
            "kind": self.kind,
            "channel": self.channel,
            "upload_date": self.upload_date,
            "thumbnail": self.thumbnail,
        }


@dataclass(slots=True)
class SourceInfo:
    kind: str  # "channel", "playlist", "video"
    title: str
    channel: str
    source_url: str
    total: int
    items: list[VideoItem] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "title": self.title,
            "channel": self.channel,
            "source_url": self.source_url,
            "total": self.total,
            "items": [item.to_dict() for item in self.items],
        }


def normalize_channel_urls(raw_url: str, tab: str = "all") -> tuple[str, list[tuple[str, str]]]:
    """Classify a YouTube URL and return (source_kind, [(fetch_url, default_item_kind), ...])."""
    text = (raw_url or "").strip()
    if not text:
        raise ValueError("请输入有效的 YouTube 频道、播放列表或视频链接")

    if re.fullmatch(r"[A-Za-z0-9_-]{11}", text):
        return "video", [(f"https://www.youtube.com/watch?v={text}", "video")]

    parsed = urllib.parse.urlparse(text)
    qs = urllib.parse.parse_qs(parsed.query)

    if "v" in qs and ("youtube.com" in parsed.netloc or "youtu.be" in parsed.netloc):
        return "video", [(text, "video")]
    if "youtu.be" in parsed.netloc:
        return "video", [(text, "video")]
    if "/shorts/" in parsed.path:
        return "video", [(text, "short")]
    if "list" in qs or "/playlist" in parsed.path:
        return "playlist", [(text, "video")]

    m_ch = _CHANNEL_RE.match(text)
    if m_ch:
        base = m_ch.group(1).rstrip("/")
        t = (tab or "all").lower()
        if t == "videos":
            return "channel", [(f"{base}/videos", "video")]
        if t == "shorts":
            return "channel", [(f"{base}/shorts", "short")]
        return "channel", [(f"{base}/videos", "video"), (f"{base}/shorts", "short")]

    return "video", [(text, "video")]


def _entry_to_item(entry: dict[str, Any], default_kind: str, fallback_channel: str) -> VideoItem | None:
    vid = entry.get("id")
    if not vid:
        return None
    vid_str = str(vid)
    url = entry.get("webpage_url") or entry.get("url") or ""
    if not str(url).startswith("http"):
        if default_kind == "short":
            url = f"https://www.youtube.com/shorts/{vid_str}"
        else:
            url = f"https://www.youtube.com/watch?v={vid_str}"

    thumbs = entry.get("thumbnails") or []
    thumb = entry.get("thumbnail") or (thumbs[-1].get("url") if thumbs else "")
    kind = "short" if "/shorts/" in str(url) else default_kind

    return VideoItem(
        index=0,
        video_id=vid_str,
        title=str(entry.get("title") or vid_str),
        url=str(url),
        duration=int(entry.get("duration") or 0),
        view_count=int(entry.get("view_count") or 0),
        kind=kind,
        channel=str(entry.get("channel") or entry.get("uploader") or fallback_channel or ""),
        upload_date=str(entry.get("upload_date") or ""),
        thumbnail=str(thumb or ""),
    )


def parse_source(
    url: str,
    tab: str = "all",
    sort_by: str = "popular",
    top: int | None = None,
    proxy: str = "",
    cookies_from_browser: str = "",
    cookies_file: str = "",
) -> SourceInfo:
    """Parse a YouTube channel, playlist, or single video and sort items."""
    source_kind, targets = normalize_channel_urls(url, tab=tab)

    ydl_opts: dict[str, Any] = {
        "extract_flat": "in_playlist",
        "quiet": True,
        "no_warnings": True,
        "ignoreerrors": True,
    }
    if proxy.strip():
        ydl_opts["proxy"] = proxy.strip()
    if cookies_from_browser.strip():
        ydl_opts["cookiesfrombrowser"] = (cookies_from_browser.strip(),)
    if cookies_file.strip():
        ydl_opts["cookiefile"] = cookies_file.strip()

    seen_ids: set[str] = set()
    items: list[VideoItem] = []
    source_title = ""
    channel_name = ""

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        for fetch_url, default_kind in targets:
            info = ydl.extract_info(fetch_url, download=False)
            if not info:
                continue

            ch = str(info.get("channel") or info.get("uploader") or "")
            if ch and not channel_name:
                channel_name = ch
            raw_title = str(info.get("title") or ch or "")
            if raw_title and not source_title:
                source_title = re.sub(r"\s*-\s*(Videos|Shorts)\s*$", "", raw_title, flags=re.I).strip()

            entries = info.get("entries")
            if entries is None:
                it = _entry_to_item(info, default_kind, channel_name)
                if it and it.video_id not in seen_ids:
                    seen_ids.add(it.video_id)
                    items.append(it)
            else:
                for entry in entries:
                    if not entry:
                        continue
                    it = _entry_to_item(entry, default_kind, channel_name)
                    if it and it.video_id not in seen_ids:
                        seen_ids.add(it.video_id)
                        items.append(it)

    sort_mode = (sort_by or "popular").strip().lower()
    if sort_mode == "popular":
        items.sort(key=lambda x: (x.view_count, x.duration), reverse=True)
    elif sort_mode == "duration":
        items.sort(key=lambda x: x.duration, reverse=True)

    if top is not None and top > 0:
        items = items[:top]

    for idx, it in enumerate(items, 1):
        it.index = idx

    return SourceInfo(
        kind=source_kind,
        title=source_title or channel_name or "YouTube Downloads",
        channel=channel_name,
        source_url=url,
        total=len(items),
        items=items,
    )
