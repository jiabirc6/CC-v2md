import asyncio
from pathlib import Path
from typing import Any
from urllib.parse import quote
import httpx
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
    def __init__(
        self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None
    ) -> None:
        self.settings = settings
        self.transport = transport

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

    async def _extract_youtube_via_gemini(self, url: str) -> MediaInfo:
        proxy = (
            self.settings.proxy_url
            if (self.settings.llm_use_proxy or self.settings.proxy_url)
            else None
        )
        client_kwargs: dict[str, Any] = {"timeout": 90.0}
        if self.transport is not None:
            client_kwargs["transport"] = self.transport
        elif proxy and self.settings.llm_use_proxy:
            client_kwargs["proxy"] = proxy

        title = "YouTube 视频"
        author = "YouTube 创作者"
        async with httpx.AsyncClient(**client_kwargs) as client:
            try:
                oe_resp = await client.get(
                    f"https://www.youtube.com/oembed?format=json&url={quote(url, safe='')}"
                )
                if oe_resp.status_code == 200:
                    oe = oe_resp.json()
                    title = (oe.get("title") or title).strip()
                    author = (oe.get("author_name") or author).strip()
            except Exception:
                pass

            endpoint = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{self.settings.llm_model}:generateContent?key={self.settings.llm_api_key}"
            )
            payload = {
                "contents": [
                    {
                        "parts": [
                            {"file_data": {"file_uri": url}},
                            {
                                "text": "请提取这个YouTube视频的完整口播逐字稿。只输出转录后的纯文本内容，不要添加开场白、总结或额外解释。"
                            },
                        ]
                    }
                ]
            }
            resp: httpx.Response | None = None
            for attempt in range(3):
                resp = await client.post(endpoint, json=payload)
                if resp.status_code in (429, 503) and attempt < 2:
                    await asyncio.sleep(2 * (attempt + 1))
                    continue
                break
            assert resp is not None
            if resp.status_code >= 400:
                raise RuntimeError(
                    f"Gemini 解析 YouTube 视频失败 ({resp.status_code}): {resp.text[:300]}"
                )
            data = resp.json()
            candidates = data.get("candidates") or []
            parts = (
                candidates[0].get("content", {}).get("parts", [])
                if candidates
                else []
            )
            transcript = "".join(p.get("text", "") for p in parts).strip()
            if not transcript:
                raise RuntimeError("Gemini 未能提取到 YouTube 视频内容")

        return MediaInfo(
            title=title,
            author=author,
            platform="youtube",
            url=url,
            subtitles_text=transcript,
        )

    async def extract(self, url: str, platform: str, work_dir: Path) -> MediaInfo:
        work_dir.mkdir(parents=True, exist_ok=True)
        try:
            return await asyncio.to_thread(self._run_sync, url, platform, work_dir)
        except Exception as ytdlp_exc:
            can_gemini_fallback = (
                platform == "youtube"
                and bool(self.settings.llm_api_key)
                and "generativelanguage.googleapis.com" in self.settings.llm_base_url
            )
            if not can_gemini_fallback:
                raise
            try:
                return await self._extract_youtube_via_gemini(url)
            except Exception as gemini_exc:
                raise RuntimeError(
                    f"{ytdlp_exc}；Gemini 备用解析也失败: {gemini_exc}"
                ) from gemini_exc
