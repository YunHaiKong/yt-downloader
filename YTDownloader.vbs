Set WshShell = CreateObject("WScript.Shell")
WshShell.Run "cmd /c set PYTHONUTF8=1 && python -m yt_downloader.desktop", 0, False
