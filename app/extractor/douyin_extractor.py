import json
from pathlib import Path
import re
import httpx

from app.config import Settings
from app.extractor.base import BaseExtractor, MediaInfo
from app.extractor.ytdlp_extractor import YtDlpExtractor

AWEME_ID_RE = re.compile(r"/(?:video|note)/(\d+)")
ROUTER_DATA_RE = re.compile(r"window\._ROUTER_DATA\s*=\s*(\{.*?\})\s*;?\s*</script>", re.DOTALL)

MOBILE_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
)


def extract_aweme_id_from_url(url: str) -> str | None:
    match = AWEME_ID_RE.search(url)
    return match.group(1) if match else None


def _parse_router_data(html: str) -> dict | None:
    match = ROUTER_DATA_RE.search(html)
    if not match:
        return None
    try:
        data = json.loads(match.group(1))
    except json.JSONDecodeError:
        return None
    loader_data = data.get("loaderData") or {}
    for value in loader_data.values():
        if isinstance(value, dict) and "videoInfoRes" in value:
            items = (value.get("videoInfoRes") or {}).get("item_list") or []
            if items:
                return items[0]
    return None


class DouyinExtractor(BaseExtractor):
    """Douyin extractor: resolves share shortlinks directly, falls back to yt-dlp."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.ytdlp_fallback = YtDlpExtractor(settings)

    async def extract(self, url: str, platform: str, work_dir: Path) -> MediaInfo:
        work_dir.mkdir(parents=True, exist_ok=True)
        headers = {"User-Agent": MOBILE_UA, "Referer": "https://www.douyin.com/"}
        final_url = url

        try:
            async with httpx.AsyncClient(
                follow_redirects=True, timeout=20.0, headers=headers
            ) as client:
                resp = await client.get(url)
                resolved_url = str(resp.url)
                aweme_id = extract_aweme_id_from_url(resolved_url)

                if aweme_id:
                    final_url = resolved_url
                    share_url = f"https://www.iesdouyin.com/share/video/{aweme_id}/"
                    page_resp = await client.get(share_url)
                    item = _parse_router_data(page_resp.text)
                    if item:
                        play_urls = (
                            ((item.get("video") or {}).get("play_addr") or {})
                            .get("url_list")
                            or []
                        )
                        if play_urls:
                            stream_url = play_urls[0].replace("playwm", "play")
                            media_resp = await client.get(stream_url)
                            media_resp.raise_for_status()
                            content_type = media_resp.headers.get("content-type", "").lower()
                            if media_resp.content and not content_type.startswith("text/html"):
                                media_path = work_dir / f"{aweme_id}.mp4"
                                media_path.write_bytes(media_resp.content)
                                title = (item.get("desc") or f"抖音视频_{aweme_id}").strip()
                                author = (
                                    (item.get("author") or {}).get("nickname") or "抖音用户"
                                ).strip()
                                duration_ms = item.get("duration") or 0
                                return MediaInfo(
                                    title=title,
                                    author=author,
                                    platform="douyin",
                                    url=f"https://www.douyin.com/video/{aweme_id}",
                                    duration=int(duration_ms / 1000) if duration_ms else None,
                                    audio_path=media_path,
                                )
        except httpx.HTTPError:
            pass

        # Fallback to yt-dlp (uses cookies.txt if configured)
        try:
            return await self.ytdlp_fallback.extract(final_url, "douyin", work_dir)
        except Exception as exc:
            raise RuntimeError(
                f"抖音视频解析失败（若遇风控请在 .env 配置 COOKIES_FILE）: {exc}"
            ) from exc
