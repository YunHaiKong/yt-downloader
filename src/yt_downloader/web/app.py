"""FastAPI backend for yt-downloader Desktop & Web UI."""

from __future__ import annotations

import os
import subprocess
import sys
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from yt_downloader.api import SourceInfo, VideoItem, parse_source
from yt_downloader.config import FORMAT_OPTIONS
from yt_downloader.downloader import (
    DownloadOptions,
    DownloadProgress,
    download_single_item,
)


def _resolve_static_dir() -> Path:
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidate = Path(meipass) / "yt_downloader" / "web" / "static"
        if candidate.exists():
            return candidate
    return Path(__file__).resolve().parent / "static"


STATIC_DIR = _resolve_static_dir()

app = FastAPI(title="yt-downloader Desktop & Web UI", version="0.1.0")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

_folder_picker_hook: Callable[[], str] | None = None


def set_folder_picker_hook(hook: Callable[[], str] | None) -> None:
    global _folder_picker_hook
    _folder_picker_hook = hook


class ParseRequest(BaseModel):
    url: str
    tab: str = "all"
    sort_by: str = "popular"
    top: int | None = None
    proxy: str = ""
    cookies_from_browser: str = ""
    cookies_file: str = ""


class DownloadTaskRequest(BaseModel):
    source_url: str
    source_title: str
    source_kind: str
    source_total: int
    items: list[dict[str, Any]]
    output_dir: str = Field(default_factory=lambda: str(Path.cwd() / "downloads"))
    quality: str = "1080p"
    fmt: str = "mp4"
    subs: str = "en+zh"
    concurrency: int = 2
    subfolder: bool = True
    overwrite: bool = False
    proxy: str = ""
    cookies_from_browser: str = ""
    cookies_file: str = ""


class OpenFolderRequest(BaseModel):
    path: str
    select_file: bool = False


class DownloadManager:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._tasks: dict[str, dict[str, Any]] = {}
        self._cancel_events: dict[str, threading.Event] = {}
        self._executor = ThreadPoolExecutor(max_workers=2)

    def submit(self, req: DownloadTaskRequest) -> list[str]:
        if req.fmt.lower() not in FORMAT_OPTIONS:
            raise ValueError(f"不支持的格式: {req.fmt}")

        source = SourceInfo(
            kind=req.source_kind,
            title=req.source_title,
            channel=req.source_title,
            source_url=req.source_url,
            total=req.source_total,
        )
        opts = DownloadOptions(
            output_dir=Path(req.output_dir),
            quality=req.quality,
            fmt=req.fmt,
            subs=req.subs,
            concurrency=max(1, min(req.concurrency, 4)),
            subfolder=req.subfolder,
            overwrite=req.overwrite,
            proxy=req.proxy,
            cookies_from_browser=req.cookies_from_browser,
            cookies_file=req.cookies_file,
        )

        created: list[str] = []
        for raw in req.items:
            task_id = uuid.uuid4().hex[:10]
            item = VideoItem(
                index=int(raw["index"]),
                video_id=str(raw["video_id"]),
                title=str(raw["title"]),
                url=str(raw["url"]),
                duration=int(raw.get("duration") or 0),
                view_count=int(raw.get("view_count") or 0),
                kind=str(raw.get("kind") or "video"),
                channel=str(raw.get("channel") or ""),
            )
            ev = threading.Event()
            with self._lock:
                self._cancel_events[task_id] = ev
                self._tasks[task_id] = {
                    "task_id": task_id,
                    "item_index": item.index,
                    "video_id": item.video_id,
                    "title": item.title,
                    "stage": "queued",
                    "downloaded_bytes": 0,
                    "total_bytes": 0,
                    "speed_bps": 0.0,
                    "percent": 0.0,
                    "output_path": "",
                    "quality_label": "",
                    "subtitles_note": "",
                    "error": "",
                }

            def _run(tid: str = task_id, it: VideoItem = item, cev: threading.Event = ev) -> None:
                def _cb(prog: DownloadProgress) -> None:
                    with self._lock:
                        if tid in self._tasks:
                            self._tasks[tid].update(prog.to_dict())

                download_single_item(it, source, opts, on_progress=_cb, cancel_event=cev)

            self._executor.submit(_run)
            created.append(task_id)
        return created

    def list_tasks(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._tasks.values())

    def cancel(self, task_id: str) -> bool:
        with self._lock:
            ev = self._cancel_events.get(task_id)
            if not ev:
                return False
            ev.set()
            if task_id in self._tasks and self._tasks[task_id]["stage"] == "queued":
                self._tasks[task_id]["stage"] = "cancelled"
            return True

    def clear_finished(self) -> int:
        terminal = {"done", "skipped", "failed", "cancelled"}
        with self._lock:
            gone = [tid for tid, t in self._tasks.items() if t.get("stage") in terminal]
            for tid in gone:
                self._tasks.pop(tid, None)
                self._cancel_events.pop(tid, None)
            return len(gone)


manager = DownloadManager()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.post("/api/parse")
def api_parse(req: ParseRequest) -> dict[str, Any]:
    try:
        info = parse_source(
            url=req.url,
            tab=req.tab,
            sort_by=req.sort_by,
            top=req.top,
            proxy=req.proxy,
            cookies_from_browser=req.cookies_from_browser,
            cookies_file=req.cookies_file,
        )
        return info.to_dict()
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/downloads")
def api_create_downloads(req: DownloadTaskRequest) -> dict[str, Any]:
    try:
        ids = manager.submit(req)
        return {"task_ids": ids, "count": len(ids)}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/downloads")
def api_list_downloads() -> dict[str, Any]:
    return {"tasks": manager.list_tasks()}


@app.post("/api/downloads/{task_id}/cancel")
def api_cancel_download(task_id: str) -> dict[str, bool]:
    if not manager.cancel(task_id):
        raise HTTPException(status_code=404, detail="任务不存在")
    return {"cancelled": True}


@app.delete("/api/downloads/finished")
def api_clear_finished() -> dict[str, int]:
    return {"removed": manager.clear_finished()}


@app.post("/api/system/pick-folder")
def api_pick_folder() -> dict[str, str]:
    if _folder_picker_hook is not None:
        try:
            return {"path": _folder_picker_hook() or ""}
        except Exception:
            pass
    try:
        import tkinter as tk
        from tkinter import filedialog

        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        selected = filedialog.askdirectory(title="选择视频保存目录")
        root.destroy()
        return {"path": str(Path(selected)) if selected else ""}
    except Exception:
        return {"path": ""}


@app.post("/api/system/open-folder")
def api_open_folder(req: OpenFolderRequest) -> dict[str, bool]:
    target = Path(req.path).expanduser()
    if not target.exists():
        target = target.parent
    if not target.exists():
        raise HTTPException(status_code=404, detail="目标路径不存在")

    if sys.platform == "win32":
        if req.select_file and target.is_file():
            subprocess.Popen(["explorer", "/select,", str(target)])
        else:
            folder = target if target.is_dir() else target.parent
            os.startfile(str(folder))  # type: ignore[attr-defined]
        return {"opened": True}

    opener = "open" if sys.platform == "darwin" else "xdg-open"
    folder = target if target.is_dir() else target.parent
    subprocess.Popen([opener, str(folder)])
    return {"opened": True}
