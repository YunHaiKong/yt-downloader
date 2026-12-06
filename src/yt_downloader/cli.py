"""Typer CLI for yt-downloader."""

from __future__ import annotations

import threading
import webbrowser
from pathlib import Path
from typing import Optional

import typer
import uvicorn
from rich.console import Console
from rich.progress import (
    BarColumn,
    DownloadColumn,
    Progress,
    SpinnerColumn,
    TextColumn,
    TimeRemainingColumn,
    TransferSpeedColumn,
)
from rich.table import Table

from yt_downloader.api import parse_source
from yt_downloader.config import (
    FORMAT_OPTIONS,
    QUALITY_OPTIONS,
    SUBTITLE_MODES,
    format_views,
    parse_item_selection,
)
from yt_downloader.downloader import (
    DownloadOptions,
    DownloadProgress,
    download_collection,
)

app = typer.Typer(
    name="yt-dl",
    help="YouTube 频道、播放列表与视频下载器 (桌面端 + Web UI + CLI)",
    no_args_is_help=True,
    add_completion=False,
)
console = Console()


def _fmt_dur(sec: int) -> str:
    if sec <= 0:
        return "Short"
    m, s = divmod(sec, 60)
    h, m = divmod(m, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


@app.command()
def info(
    url: str = typer.Argument(..., help="YouTube 频道 / 播放列表 / 视频链接"),
    tab: str = typer.Option("all", "--tab", help="频道范围: all / videos / shorts"),
    sort: str = typer.Option("popular", "--sort", help="排序: popular / latest / duration"),
    top: Optional[int] = typer.Option(None, "--top", help="仅显示前 N 个"),
    proxy: str = typer.Option("", "--proxy", help="可选 HTTP/SOCKS5 代理"),
    cookies_from_browser: str = typer.Option("", "--cookies-from-browser", help="从浏览器读取 Cookie (chrome/edge/firefox)"),
    cookies: str = typer.Option("", "--cookies", help="Netscape cookies.txt 文件路径"),
) -> None:
    """解析并排序展示 YouTube 频道、播放列表或视频信息。"""
    src = parse_source(
        url, tab=tab, sort_by=sort, top=top, proxy=proxy,
        cookies_from_browser=cookies_from_browser, cookies_file=cookies,
    )
    console.print(
        f"\n[bold red]{src.title}[/bold red]  [dim]({src.kind}, 共 {src.total} 项, 排序: {sort})[/dim]"
    )
    table = Table(show_header=True, header_style="bold")
    table.add_column("#", justify="right", width=4)
    table.add_column("ID", width=13)
    table.add_column("类型", width=7)
    table.add_column("播放量", justify="right", width=9)
    table.add_column("时长", justify="right", width=9)
    table.add_column("标题")
    for it in src.items:
        table.add_row(
            str(it.index),
            it.video_id,
            "Short" if it.kind == "short" else "Video",
            format_views(it.view_count),
            _fmt_dur(it.duration),
            it.title,
        )
    console.print(table)


@app.command()
def download(
    url: str = typer.Argument(..., help="YouTube 频道 / 播放列表 / 视频链接"),
    output: Path = typer.Option(Path("downloads"), "-o", "--output", help="输出目录"),
    tab: str = typer.Option("all", "--tab", help="频道范围: all / videos / shorts"),
    sort: str = typer.Option("popular", "--sort", help="排序: popular / latest / duration"),
    top: Optional[int] = typer.Option(None, "--top", help="仅下载排序后的前 N 个"),
    quality: str = typer.Option(
        "1080p", "-q", "--quality", help=f"清晰度 ({'/'.join(QUALITY_OPTIONS.keys())})"
    ),
    fmt: str = typer.Option(
        "mp4", "-f", "--format", help=f"格式 ({'/'.join(FORMAT_OPTIONS)})"
    ),
    subs: str = typer.Option(
        "en+zh", "--subs", help=f"字幕 ({'/'.join(SUBTITLE_MODES.keys())})"
    ),
    concurrency: int = typer.Option(2, "-j", "--concurrency", help="并发数 (1-4)"),
    items: str = typer.Option("all", "--items", help="指定下载序号，如 '1-10,15'"),
    no_subfolder: bool = typer.Option(False, "--no-subfolder", help="不自动创建子文件夹"),
    overwrite: bool = typer.Option(False, "--overwrite", help="覆盖已存在文件"),
    proxy: str = typer.Option("", "--proxy", help="可选代理地址"),
    cookies_from_browser: str = typer.Option("", "--cookies-from-browser", help="从浏览器读取 Cookie (chrome/edge/firefox)"),
    cookies: str = typer.Option("", "--cookies", help="Netscape cookies.txt 文件路径"),
) -> None:
    """一键下载 YouTube 频道热门视频、播放列表或单视频。"""
    src = parse_source(
        url, tab=tab, sort_by=sort, top=top, proxy=proxy,
        cookies_from_browser=cookies_from_browser, cookies_file=cookies,
    )
    selected_indices = set(parse_item_selection(items, src.total))
    target_items = [it for it in src.items if it.index in selected_indices]
    if not target_items:
        console.print("[yellow]没有匹配到需要下载的视频。[/yellow]")
        raise typer.Exit(code=1)

    console.print(
        f"[bold red]开始下载:[/bold red] {src.title} ({len(target_items)}/{src.total} 项) "
        f"-> [green]{output}[/green] [dim][{quality} | {fmt} | subs={subs}][/dim]"
    )

    opts = DownloadOptions(
        output_dir=output,
        quality=quality,
        fmt=fmt,
        subs=subs,
        concurrency=concurrency,
        subfolder=not no_subfolder,
        overwrite=overwrite,
        proxy=proxy,
        cookies_from_browser=cookies_from_browser,
        cookies_file=cookies,
    )

    lock = threading.Lock()
    task_ids: dict[int, int] = {}

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        DownloadColumn(),
        TransferSpeedColumn(),
        TimeRemainingColumn(),
        console=console,
    ) as progress:
        for it in target_items:
            task_ids[it.index] = progress.add_task(f"{it.index:02d}. {it.title[:30]}", total=None)

        def on_prog(p: DownloadProgress) -> None:
            with lock:
                tid = task_ids.get(p.item_index)
                if tid is None:
                    return
                tag = {
                    "fetching": "解析",
                    "downloading": "下载",
                    "muxing": "混流",
                    "done": "完成",
                    "skipped": "跳过",
                    "failed": "失败",
                    "cancelled": "取消",
                }.get(p.stage, p.stage)
                desc = f"{p.item_index:02d}. [{tag}] {p.title[:28]}"
                if p.stage in ("done", "skipped"):
                    tot = p.total_bytes or 100
                    progress.update(tid, description=desc, total=tot, completed=tot)
                elif p.stage in ("failed", "cancelled"):
                    progress.update(tid, description=f"[red]{desc}[/red]")
                elif p.total_bytes > 0:
                    progress.update(tid, description=desc, total=p.total_bytes, completed=p.downloaded_bytes)
                else:
                    progress.update(tid, description=desc)

        results = download_collection(src, target_items, opts, on_progress=on_prog)

    done_cnt = sum(1 for r in results if r.stage == "done")
    skip_cnt = sum(1 for r in results if r.stage == "skipped")
    fail_list = [r for r in results if r.stage == "failed"]

    console.print(
        f"\n[bold]下载汇总:[/bold] [green]成功 {done_cnt}[/green] · "
        f"[yellow]跳过 {skip_cnt}[/yellow] · [red]失败 {len(fail_list)}[/red]"
    )
    if fail_list:
        for f in fail_list:
            console.print(f"  [red]- {f.item_index:02d}. {f.title}: {f.error}[/red]")
        raise typer.Exit(code=1)


@app.command()
def ui(
    host: str = typer.Option("127.0.0.1", "--host", help="监听地址"),
    port: int = typer.Option(8775, "--port", help="监听端口"),
    no_browser: bool = typer.Option(False, "--no-browser", help="不自动打开浏览器"),
) -> None:
    """启动本地 Web UI 界面。"""
    url = f"http://{host}:{port}"
    console.print(f"[bold red]yt-downloader Web UI 已启动:[/bold red] {url}")
    if not no_browser:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    uvicorn.run("yt_downloader.web.app:app", host=host, port=port, log_level="warning")


def launch_ui() -> None:
    ui(host="127.0.0.1", port=8775, no_browser=False)


@app.command(name="app")
def desktop_app() -> None:
    """启动独立原生桌面客户端窗口（打开即用）。"""
    from yt_downloader.desktop import main as launch_desktop

    launch_desktop()
