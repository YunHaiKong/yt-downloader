<div align="center">

<img src="docs/images/banner.svg" alt="yt-downloader banner" width="100%" />

<p>
  <a href="https://github.com/YunHaiKong/yt-downloader/releases"><img src="https://img.shields.io/badge/Release-v0.1.0-ff2b4a?style=flat-square" alt="Release v0.1.0"></a>
  <a href="https://www.python.org/downloads/"><img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.10+"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-green?style=flat-square" alt="License: MIT"></a>
  <a href="https://github.com/yt-dlp/yt-dlp"><img src="https://img.shields.io/badge/Engine-yt--dlp%20%2B%20FFmpeg-3b82f6?style=flat-square" alt="yt-dlp + FFmpeg"></a>
  <a href=".agents/skills/yt-downloader/SKILL.md"><img src="https://img.shields.io/badge/AI%20Agent-Skill%20Ready-52c41a?style=flat-square" alt="AI Agent Skill"></a>
</p>

<p>
  <a href="#功能特性">功能特性</a> •
  <a href="#快速开始">快速开始</a> •
  <a href="docs/TUTORIAL.md">图文教程</a> •
  <a href="#cli-命令与参数速查">CLI 速查</a> •
  <a href="#ai-agent-skill-集成">Agent Skill</a> •
  <a href="#常见问题-faq">FAQ</a>
</p>

</div>

---

**`yt-downloader`** 是一个开源的 YouTube 频道、播放列表与视频下载工具，提供 **独立桌面客户端（`.exe` 打开即用）**、**本地 Web UI**、**CLI 命令行** 与 **AI Agent Skill**。支持按 **最热门（播放量降序）** 抓取整个频道（Videos + Shorts），一键下载 1080P/4K MP4 并自动附带英文 & 简体中文 `.srt` 字幕。

## 功能特性

- **频道热门全量抓取**：输入 `@handle`（如 `https://www.youtube.com/@EnglishWithEvie`），自动合并长视频（Videos）与短视频（Shorts），支持按 **播放量降序 (`popular`) / 最新 (`latest`) / 时长 (`duration`)** 排序并支持 `--top N` 截取前 N 个最热门视频。
- **独立桌面客户端**：提供免 Python 环境的 Windows `YTDownloader.exe`（内置 FFmpeg），支持原生文件夹选择、一键定位已下载文件与实时总网速仪表盘。
- **多清晰度与格式支持**：支持 `best` / `4k` / `1440p` / `1080p` / `720p` / `480p`；输出 `mp4` / `mkv` / `webm` / `m4a` / `mp3`。
- **双语字幕自动转换**：支持自动下载官方/自动生成的英文、简体中文字幕并转为通用 `.srt`；遇到字幕限流（HTTP 429）时自动降级保护，确保 1080P 视频完整保存。

---

## 快速开始

### 方式一：Windows 独立客户端（打开即用，免安装 Python）

前往 [GitHub Releases](https://github.com/YunHaiKong/yt-downloader/releases/latest) 下载 **`YTDownloader.exe`**，双击即可打开原生桌面客户端窗口（内置 FFmpeg）。

### 方式二：从源码安装（CLI + 桌面端 + Web UI）

```bash
git clone https://github.com/YunHaiKong/yt-downloader.git
cd yt-downloader
pip install -e .
```

### 启动桌面客户端或 CLI 下载

```powershell
# 启动独立原生桌面客户端
yt-dl app

# 或在终端一键按热门顺序下载整个频道（1080P MP4 + 中英字幕）
$env:PYTHONUTF8 = "1"
yt-dl download "https://www.youtube.com/@EnglishWithEvie" -o "./downloads" --tab all --sort popular -q 1080p -f mp4 --subs en+zh -j 2
```

---

## CLI 命令与参数速查

| 命令 | 说明 |
| --- | --- |
| `yt-dl info <URL>` | 解析频道/列表并按热门/时长/最新排序预览 |
| `yt-dl download <URL>` | 批量下载视频、音频与字幕 |
| `yt-dl app` | 启动独立原生桌面客户端窗口 |
| `yt-dl ui` | 启动本地浏览器 Web UI（默认 `http://127.0.0.1:8775`） |

### `download` 常用参数

| 参数 | 说明 | 默认值 |
| --- | --- | --- |
| `-o, --output` | 保存目录 | `./downloads` |
| `--tab` | 频道范围 (`all` / `videos` / `shorts`) | `all` |
| `--sort` | 排序方式 (`popular` / `latest` / `duration`) | `popular` |
| `--top` | 仅下载前 N 个视频 | 全部 |
| `-q, --quality` | 清晰度 (`best`/`4k`/`1440p`/`1080p`/`720p`/`480p`) | `1080p` |
| `-f, --format` | 输出格式 (`mp4`/`mkv`/`webm`/`m4a`/`mp3`) | `mp4` |
| `--subs` | 字幕模式 (`en+zh`/`en`/`zh`/`none`) | `en+zh` |
| `-j, --concurrency` | 并发数 (`1`–`4`) | `2` |
| `--proxy` | 可选 HTTP/SOCKS5 代理地址 | 无 |

---

## AI Agent Skill 集成

本仓库内置标准 Skill：[`.agents/skills/yt-downloader/SKILL.md`](.agents/skills/yt-downloader/SKILL.md)。复制到 Antigravity 全局 Skill 目录（`~/.gemini/config/skills/yt-downloader/`）即可用自然语言调用下载。

## 架构概览

```mermaid
flowchart LR
    A["YouTube 频道 / 列表 / 视频"] --> B["频道与热门排序解析器<br/>(Videos + Shorts)"]
    B --> C["并发调度引擎<br/>(ThreadPool + 跳过已存在)"]
    C --> D["yt-dlp 拉流 & 字幕容错<br/>(1080P/4K + .srt)"]
    D --> E["FFmpeg 自动混流封装<br/>(MP4 / MKV / MP3)"]
```

## 常见问题 (FAQ)

<details>
<summary><strong>1. 个别视频提示字幕 HTTP 429 怎么办？</strong></summary>

`yt-downloader` 已内置字幕容错机制：当 YouTube 对高频自动翻译字幕返回 429 限流时，会自动跳过该限流字幕并继续完成 1080P MP4 视频的下载与混流。

</details>

<details>
<summary><strong>2. 如何只下载最热门的前 10 个视频？</strong></summary>

在桌面端勾选「前10热门」，或在 CLI 添加 `--sort popular --top 10` 参数即可。

</details>

<details>
<summary><strong>3. 遇到 "Sign in to confirm you're not a bot" 怎么解决？</strong></summary>

部分节点或 IP 段可能触发 YouTube 人机校验。在桌面客户端的「登录态 / Cookie」下拉框中选择你已登录 YouTube 的浏览器（如 `Edge` / `Chrome`），或在 CLI 添加 `--cookies-from-browser edge` / `--cookies cookies.txt` 即可。

</details>

## 开发与协议

```bash
pip install -e .
python -m pytest -v
```

详情请查阅 [docs/TUTORIAL.md](docs/TUTORIAL.md) 与 [CONTRIBUTING.md](CONTRIBUTING.md)。本项目基于 [MIT License](LICENSE) 开源。
