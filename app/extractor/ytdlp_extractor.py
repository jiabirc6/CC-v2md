import asyncio
from pathlib import Path
from typing import Any
import yt_dlp

from app.config import Settings
from app.extractor.base import BaseExtractor, MediaInfo, clean_subtitle_text


def build_ytdlp_opts(
    output_dir: Path,
    proxy: str | None,
    cookies_file: str,
    use_proxy: bool,
) -> dict[str, Any]:
    opts: dict[str, Any] = {
        "format": "bestaudio/best",
        "outtmpl": str(output_dir / "%(id)s.%(ext)s"),
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "writesubtitles": True,
        "writeautomaticsub": True,
        "subtitleslangs": ["zh-Hans", "zh-CN", "zh", "en", "en-US"],
        "subtitlesformat": "vtt/srt/best",
    }
    if use_proxy and proxy:
        opts["proxy"] = proxy
    if cookies_file and Path(cookies_file).is_file():
        opts["cookiefile"] = cookies_file
    return opts


def _find_best_subtitle(output_dir: Path) -> str | None:
    sub_files = sorted(
        list(output_dir.glob("*.vtt")) + list(output_dir.glob("*.srt")),
        key=lambda p: p.stat().st_size,
        reverse=True,
    )
    for sub_file in sub_files:
        text = clean_subtitle_text(sub_file.read_text(encoding="utf-8", errors="ignore"))
        if len(text) >= 20:
            return text
    return None


def _find_media_file(output_dir: Path) -> Path | None:
    ignore_exts = {".vtt", ".srt", ".ass", ".ttml", ".lrc", ".part", ".ytdl", ".json"}
    candidates = [
        p for p in output_dir.iterdir()
        if p.is_file() and p.suffix.lower() not in ignore_exts
    ]
    if not candidates:
        return None
    return max(candidates, key=lambda p: p.stat().st_size)


class YtDlpExtractor(BaseExtractor):
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def _run_sync(self, url: str, platform: str, work_dir: Path) -> MediaInfo:
        use_proxy = platform in ("youtube", "x", "generic")
        opts = build_ytdlp_opts(
            output_dir=work_dir,
            proxy=self.settings.proxy_url,
            cookies_file=self.settings.cookies_file,
            use_proxy=use_proxy,
        )
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=True)
        except yt_dlp.utils.DownloadError as exc:
            raise RuntimeError(f"yt-dlp 解析/下载失败: {exc}") from exc

        if not info:
            raise RuntimeError("未能获取到视频元信息")

        title = (info.get("title") or "未命名视频").strip()
        author = (info.get("uploader") or info.get("channel") or "未知作者").strip()
        duration = info.get("duration")
        webpage_url = info.get("webpage_url") or url

        subtitles_text = _find_best_subtitle(work_dir)
        audio_path = None if subtitles_text else _find_media_file(work_dir)
        if not subtitles_text and not audio_path:
            raise RuntimeError("未能获取到视频字幕或音视频文件")

        return MediaInfo(
            title=title,
            author=author,
            platform=platform,
            url=webpage_url,
            duration=int(duration) if duration else None,
            subtitles_text=subtitles_text,
            audio_path=audio_path,
        )

    async def extract(self, url: str, platform: str, work_dir: Path) -> MediaInfo:
        work_dir.mkdir(parents=True, exist_ok=True)
        return await asyncio.to_thread(self._run_sync, url, platform, work_dir)
