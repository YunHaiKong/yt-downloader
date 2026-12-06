"""Concurrent YouTube downloader with FFmpeg muxing, subtitle resilience, and cancellation."""

from __future__ import annotations

import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import yt_dlp

from yt_downloader.api import SourceInfo, VideoItem
from yt_downloader.config import (
    FORMAT_OPTIONS,
    QUALITY_OPTIONS,
    SUBTITLE_MODES,
    get_ffmpeg_path,
    sanitize_filename,
)


@dataclass(slots=True)
class DownloadOptions:
    output_dir: Path
    quality: str = "1080p"
    fmt: str = "mp4"
    subs: str = "en+zh"
    concurrency: int = 2
    subfolder: bool = True
    overwrite: bool = False
    index_prefix: bool = True
    proxy: str = ""
    cookies_from_browser: str = ""
    cookies_file: str = ""


@dataclass(slots=True)
class DownloadProgress:
    item_index: int
    video_id: str
    title: str
    stage: str  # queued, fetching, downloading, muxing, done, skipped, failed, cancelled
    downloaded_bytes: int = 0
    total_bytes: int = 0
    speed_bps: float = 0.0
    percent: float = 0.0
    output_path: str = ""
    quality_label: str = ""
    subtitles_note: str = ""
    error: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "item_index": self.item_index,
            "video_id": self.video_id,
            "title": self.title,
            "stage": self.stage,
            "downloaded_bytes": self.downloaded_bytes,
            "total_bytes": self.total_bytes,
            "speed_bps": self.speed_bps,
            "percent": self.percent,
            "output_path": self.output_path,
            "quality_label": self.quality_label,
            "subtitles_note": self.subtitles_note,
            "error": self.error,
        }


ProgressCallback = Callable[[DownloadProgress], None]


def build_format_spec(quality: str, fmt: str) -> str:
    """Build yt-dlp format selector string."""
    f = (fmt or "mp4").lower()
    if f in ("m4a", "mp3"):
        return "bestaudio[ext=m4a]/bestaudio/best"

    max_h = QUALITY_OPTIONS.get((quality or "1080p").lower())
    if max_h is None:
        if f == "mp4":
            return "bestvideo[ext=mp4]+bestaudio[ext=m4a]/bestvideo+bestaudio/best"
        return "bestvideo+bestaudio/best"

    if f == "mp4":
        return (
            f"bestvideo[height<={max_h}][ext=mp4]+bestaudio[ext=m4a]/"
            f"bestvideo[height<={max_h}]+bestaudio/best[height<={max_h}]/best"
        )
    return f"bestvideo[height<={max_h}]+bestaudio/best[height<={max_h}]/best"


def resolve_output_stem(item: VideoItem, source: SourceInfo, opts: DownloadOptions) -> Path:
    """Resolve target directory and filename stem (without extension)."""
    base_dir = Path(opts.output_dir)
    if opts.subfolder and source.kind in ("channel", "playlist"):
        base_dir = base_dir / sanitize_filename(source.title)
    base_dir.mkdir(parents=True, exist_ok=True)

    use_prefix = opts.index_prefix and source.total > 1
    safe_title = sanitize_filename(item.title)
    stem = f"{item.index:02d} - {safe_title}" if use_prefix else safe_title
    return base_dir / stem


def download_single_item(
    item: VideoItem,
    source: SourceInfo,
    opts: DownloadOptions,
    on_progress: ProgressCallback | None = None,
    cancel_event: threading.Event | None = None,
) -> DownloadProgress:
    """Download a single YouTube video with subtitles and FFmpeg muxing."""
    def emit(prog: DownloadProgress) -> DownloadProgress:
        if on_progress:
            on_progress(prog)
        return prog

    if cancel_event and cancel_event.is_set():
        return emit(
            DownloadProgress(
                item_index=item.index,
                video_id=item.video_id,
                title=item.title,
                stage="cancelled",
            )
        )

    fmt = (opts.fmt or "mp4").lower()
    if fmt not in FORMAT_OPTIONS:
        return emit(
            DownloadProgress(
                item_index=item.index,
                video_id=item.video_id,
                title=item.title,
                stage="failed",
                error=f"不支持的格式: {opts.fmt}",
            )
        )

    stem_path = resolve_output_stem(item, source, opts)
    expected_path = stem_path.with_suffix(f".{fmt}")
    if expected_path.exists() and expected_path.stat().st_size > 0 and not opts.overwrite:
        sz = expected_path.stat().st_size
        return emit(
            DownloadProgress(
                item_index=item.index,
                video_id=item.video_id,
                title=item.title,
                stage="skipped",
                downloaded_bytes=sz,
                total_bytes=sz,
                percent=100.0,
                output_path=str(expected_path),
                quality_label=f"{opts.quality} · {fmt.upper()}",
            )
        )

    ffmpeg_exe = get_ffmpeg_path()
    emit(
        DownloadProgress(
            item_index=item.index,
            video_id=item.video_id,
            title=item.title,
            stage="fetching",
            output_path=str(expected_path),
        )
    )

    def _run_ydl(sub_mode: str) -> None:
        sub_langs = SUBTITLE_MODES.get(sub_mode, [])
        postprocessors: list[dict[str, Any]] = []
        if fmt in ("m4a", "mp3"):
            postprocessors.append(
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": fmt,
                    "preferredquality": "192" if fmt == "mp3" else "0",
                }
            )
        if sub_langs and fmt not in ("m4a", "mp3"):
            postprocessors.append({"key": "FFmpegSubtitlesConvertor", "format": "srt"})

        def _prog_hook(d: dict[str, Any]) -> None:
            if cancel_event and cancel_event.is_set():
                raise yt_dlp.utils.DownloadCancelled("用户取消下载")
            st = d.get("status")
            if st == "downloading":
                dl = int(d.get("downloaded_bytes") or 0)
                tot = int(d.get("total_bytes") or d.get("total_bytes_estimate") or 0)
                spd = float(d.get("speed") or 0.0)
                pct = (dl / tot * 100.0) if tot > 0 else 0.0
                emit(
                    DownloadProgress(
                        item_index=item.index,
                        video_id=item.video_id,
                        title=item.title,
                        stage="downloading",
                        downloaded_bytes=dl,
                        total_bytes=tot,
                        speed_bps=spd,
                        percent=pct,
                        output_path=str(expected_path),
                        quality_label=f"{opts.quality} · {fmt.upper()}",
                    )
                )
            elif st == "finished":
                emit(
                    DownloadProgress(
                        item_index=item.index,
                        video_id=item.video_id,
                        title=item.title,
                        stage="muxing",
                        percent=100.0,
                        output_path=str(expected_path),
                        quality_label=f"{opts.quality} · {fmt.upper()}",
                    )
                )

        ydl_opts: dict[str, Any] = {
            "format": build_format_spec(opts.quality, fmt),
            "outtmpl": f"{stem_path}.%(ext)s",
            "ffmpeg_location": ffmpeg_exe,
            "js_runtimes": {"node": {}},
            "remote_components": {"ejs:github"},
            "quiet": True,
            "no_warnings": True,
            "retries": 4,
            "fragment_retries": 4,
            "continuedl": True,
            "overwrites": opts.overwrite,
            "progress_hooks": [_prog_hook],
            "postprocessors": postprocessors,
        }
        if fmt not in ("m4a", "mp3"):
            ydl_opts["merge_output_format"] = fmt
        if sub_langs and fmt not in ("m4a", "mp3"):
            ydl_opts["writesubtitles"] = True
            ydl_opts["writeautomaticsub"] = True
            ydl_opts["subtitleslangs"] = sub_langs
            ydl_opts["sleep_interval_subtitles"] = 2
        if opts.proxy.strip():
            ydl_opts["proxy"] = opts.proxy.strip()
        if opts.cookies_from_browser.strip():
            ydl_opts["cookiesfrombrowser"] = (opts.cookies_from_browser.strip(),)
        if opts.cookies_file.strip():
            ydl_opts["cookiefile"] = opts.cookies_file.strip()

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([item.url])

    sub_note = ""
    try:
        try:
            _run_ydl(opts.subs)
        except Exception as exc:
            msg = str(exc)
            if opts.subs != "none" and ("subtitle" in msg.lower() or "429" in msg):
                if opts.subs == "en+zh":
                    try:
                        sub_note = "中文字幕触发限流，已保留英文字幕"
                        _run_ydl("en")
                    except Exception:
                        sub_note = "字幕触发限流，已跳过字幕保存视频"
                        _run_ydl("none")
                else:
                    sub_note = "字幕触发限流，已跳过字幕保存视频"
                    _run_ydl("none")
            else:
                raise

        # Ensure any downloaded .vtt subtitles for this item are converted to .srt
        if opts.subs != "none":
            for vtt_file in stem_path.parent.glob(f"{stem_path.name}*.vtt"):
                srt_file = vtt_file.with_suffix(".srt")
                if not srt_file.exists():
                    subprocess.run(
                        [ffmpeg_exe, "-y", "-i", str(vtt_file), str(srt_file)],
                        capture_output=True,
                    )

        final_sz = expected_path.stat().st_size if expected_path.exists() else 0
        return emit(
            DownloadProgress(
                item_index=item.index,
                video_id=item.video_id,
                title=item.title,
                stage="done",
                downloaded_bytes=final_sz,
                total_bytes=final_sz,
                percent=100.0,
                output_path=str(expected_path),
                quality_label=f"{opts.quality} · {fmt.upper()}",
                subtitles_note=sub_note,
            )
        )
    except yt_dlp.utils.DownloadCancelled:
        return emit(
            DownloadProgress(
                item_index=item.index,
                video_id=item.video_id,
                title=item.title,
                stage="cancelled",
                output_path=str(expected_path),
                error="已取消",
            )
        )
    except Exception as exc:
        return emit(
            DownloadProgress(
                item_index=item.index,
                video_id=item.video_id,
                title=item.title,
                stage="failed",
                output_path=str(expected_path),
                error=str(exc)[:300],
            )
        )


def download_collection(
    source: SourceInfo,
    items: list[VideoItem],
    opts: DownloadOptions,
    on_progress: ProgressCallback | None = None,
    cancel_event: threading.Event | None = None,
) -> list[DownloadProgress]:
    """Download multiple YouTube videos concurrently."""
    workers = max(1, min(int(opts.concurrency), 4))
    results: list[DownloadProgress] = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futs = [
            pool.submit(download_single_item, it, source, opts, on_progress, cancel_event)
            for it in items
        ]
        for fut in as_completed(futs):
            results.append(fut.result())
    results.sort(key=lambda r: r.item_index)
    return results
