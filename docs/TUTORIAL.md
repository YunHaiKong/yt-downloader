# yt-downloader 使用教程

## 1. 桌面客户端用法
1. 从 [GitHub Releases](https://github.com/YunHaiKong/yt-downloader/releases/latest) 下载 `YTDownloader.exe` 双击打开（或命令行运行 `yt-dl app`）。
2. 粘贴 YouTube 频道链接（如 `https://www.youtube.com/@EnglishWithEvie`），选择范围（`全部`）与排序（`最热门`），点击 **「解析链接」**。
3. 点击 **「选择文件夹」** 指定保存目录，选择 `1080P`、`MP4`、`英文 + 简体中文 (.srt)`，点击 **「一键下载所选」**。

## 2. CLI 常用实战
```powershell
$env:PYTHONUTF8 = "1"
# 按最热门排序查看频道全部视频
yt-dl info "https://www.youtube.com/@EnglishWithEvie" --tab all --sort popular

# 下载全部热门视频 (1080P MP4 + 中英字幕)
yt-dl download "https://www.youtube.com/@EnglishWithEvie" -o "G:\Videos\English with Evie" --tab all --sort popular -q 1080p -f mp4 --subs en+zh -j 2

# 仅下载最热门的前 10 个音频 (MP3)
yt-dl download "https://www.youtube.com/@EnglishWithEvie" --sort popular --top 10 -f mp3 -o "./audio"
```
