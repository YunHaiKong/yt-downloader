---
name: yt-downloader
description: >-
  下载 YouTube 频道最热门视频、播放列表、Shorts 及单个视频，支持按播放量排序、
  1080P/4K MP4、中英双语字幕 (.srt)、提取音频 (M4A/MP3) 及启动独立桌面客户端。
  当用户提到「下载油管视频」、「下载 YouTube 频道热门」、「提取油管字幕/音频」、「打开 YouTube 下载器」时使用。
---

# YouTube Video & Channel Downloader (`yt-dl`)

使用 `yt-dl` CLI 与桌面客户端下载 YouTube 频道热门视频、播放列表、单视频及双语字幕。

## 1. 环境准备

- **Windows 编码**：PowerShell 中先执行 `$env:PYTHONUTF8 = "1"`。
- **安装 CLI**：`pip install "git+https://github.com/YunHaiKong/yt-downloader.git"`（或本地 `pip install -e .`）。

## 2. 标准下载流程

1. **解析并按热门排序预览**：
   ```bash
   yt-dl info "<youtube_url>" --tab all --sort popular
   ```
2. **批量下载（1080P MP4 + 中英双语字幕）**：
   ```bash
   yt-dl download "<youtube_url>" -o "./downloads" --tab all --sort popular -q 1080p -f mp4 --subs en+zh -j 2
   ```
   - `--tab`: `all` / `videos` / `shorts`
   - `--sort`: `popular` / `latest` / `duration`
   - `--top N`: 仅保留前 N 个最热门视频
   - `-q`: `best` / `4k` / `1440p` / `1080p` / `720p`
   - `-f`: `mp4` / `mkv` / `webm` / `m4a` / `mp3`
   - `--subs`: `en+zh` / `en` / `zh` / `none`

## 3. 启动桌面客户端
```bash
yt-dl app   # 原生桌面窗口
yt-dl ui    # 本地浏览器 Web UI (http://127.0.0.1:8775)
```
