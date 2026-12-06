"""Native desktop window launcher for yt-downloader."""

from __future__ import annotations

import socket
import sys
import threading
import time
import urllib.request
from pathlib import Path

import uvicorn

from yt_downloader.web.app import app as fastapi_app
from yt_downloader.web.app import set_folder_picker_hook


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _resolve_icon_path() -> Path | None:
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        p = Path(meipass) / "assets" / "icon.ico"
        if p.exists():
            return p
    p = Path(__file__).resolve().parents[2] / "assets" / "icon.ico"
    return p if p.exists() else None


def _wait_for_server(url: str, timeout: float = 10.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1.0) as resp:
                if resp.status == 200:
                    return
        except Exception:
            time.sleep(0.1)


def main() -> None:
    port = _find_free_port()
    base_url = f"http://127.0.0.1:{port}"
    config = uvicorn.Config(fastapi_app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    threading.Thread(target=server.run, daemon=True).start()
    _wait_for_server(f"{base_url}/api/downloads")

    icon_path = _resolve_icon_path()
    try:
        import webview

        window = webview.create_window(
            title="yt-downloader · YouTube 频道与热门视频下载器",
            url=base_url,
            width=1240,
            height=820,
            min_size=(960, 640),
            background_color="#0f1117",
        )

        def _pick_folder() -> str:
            res = window.create_file_dialog(webview.FOLDER_DIALOG)
            return str(res[0]) if res and len(res) > 0 else ""

        set_folder_picker_hook(_pick_folder)
        webview.start(icon=str(icon_path) if icon_path else None)
    except Exception:
        from PyQt5.QtCore import QUrl
        from PyQt5.QtGui import QIcon
        from PyQt5.QtWebEngineWidgets import QWebEngineView
        from PyQt5.QtWidgets import QApplication, QMainWindow

        qt_app = QApplication(sys.argv)
        win = QMainWindow()
        win.setWindowTitle("yt-downloader · YouTube 频道与热门视频下载器")
        win.resize(1240, 820)
        win.setMinimumSize(960, 640)
        if icon_path:
            win.setWindowIcon(QIcon(str(icon_path)))
        view = QWebEngineView()
        view.setUrl(QUrl(base_url))
        win.setCentralWidget(view)
        win.show()
        qt_app.exec_()
    finally:
        server.should_exit = True


if __name__ == "__main__":
    main()
