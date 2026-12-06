"""Build standalone single-file Windows YTDownloader.exe via PyInstaller."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENTRYPOINT = ROOT / "src" / "yt_downloader" / "desktop.py"
STATIC_DIR = ROOT / "src" / "yt_downloader" / "web" / "static"
ICON_PATH = ROOT / "assets" / "icon.ico"


def main() -> None:
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--name",
        "YTDownloader",
        "--icon",
        str(ICON_PATH),
        "--paths",
        str(ROOT / "src"),
        "--add-data",
        f"{STATIC_DIR};yt_downloader/web/static",
        "--add-data",
        f"{ICON_PATH};assets",
        "--collect-binaries",
        "imageio_ffmpeg",
        "--collect-data",
        "imageio_ffmpeg",
        "--collect-submodules",
        "yt_dlp",
        "--hidden-import",
        "uvicorn.logging",
        "--hidden-import",
        "uvicorn.loops.auto",
        "--hidden-import",
        "uvicorn.protocols.http.auto",
        "--hidden-import",
        "uvicorn.lifespan.on",
        "--hidden-import",
        "yt_downloader.web.app",
        "--hidden-import",
        "webview",
        "--hidden-import",
        "pythonnet",
        "--hidden-import",
        "clr_loader",
        "--exclude-module",
        "matplotlib",
        "--exclude-module",
        "IPython",
        "--exclude-module",
        "scipy",
        "--exclude-module",
        "numpy",
        "--exclude-module",
        "pandas",
        "--exclude-module",
        "PyQt5",
        "--exclude-module",
        "PySide6",
        "--exclude-module",
        "pytest",
        str(ENTRYPOINT),
    ]
    subprocess.run(cmd, cwd=str(ROOT), check=True)
    exe_path = ROOT / "dist" / "YTDownloader.exe"
    print(f"Built standalone executable: {exe_path} ({exe_path.stat().st_size / 1024 / 1024:.1f} MB)")


if __name__ == "__main__":
    main()
