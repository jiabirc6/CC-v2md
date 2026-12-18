import asyncio
from dataclasses import dataclass
import os
from pathlib import Path
import shutil
import time
from typing import Any
import uuid
import httpx
import yt_dlp

from app.config import Settings
from app.extractor.douyin_extractor import (
    MOBILE_UA,
    _parse_router_data,
    extract_aweme_id_from_url,
)

VIDEO_SUPPORTED_PLATFORMS = frozenset({"douyin", "x"})
VALID_VIDEO_QUALITIES = frozenset({"720p", "1080p"})
QUALITY_HEIGHT = {"720p": 720, "1080p": 1080}


@dataclass
class VideoResult:
    path: Path
    title: str
    author: str
    url: str
    platform: str
    quality: str
    duration: int | None
    size_bytes: int


def normalize_quality(quality: str | None, default: str = "720p") -> str:
    candidate = (quality or default or "720p").strip().lower()
    if candidate in VALID_VIDEO_QUALITIES:
        return candidate
    return default if default in VALID_VIDEO_QUALITIES else "720p"


def build_video_cache_path(video_dir: Path, task_id: str, quality: str) -> Path:
    q = normalize_quality(quality)
    return video_dir / f"{task_id}_{q}.mp4"


def prune_video_cache(
    video_dir: Path,
    max_mb: int,
    keep: set[Path] | None = None,
    max_age_days: int = 0,
) -> list[Path]:
    """Delete expired (>max_age_days) and oldest cached .mp4 files until within max_mb."""
    if not video_dir.is_dir():
        return []
    keep_resolved = {p.resolve() for p in (keep or set())}
    files = [p for p in video_dir.glob("*.mp4") if p.is_file()]
    files.sort(key=lambda p: p.stat().st_mtime)

    removed: list[Path] = []
    remaining: list[Path] = []
    now = time.time()
    cutoff = now - max_age_days * 86400 if max_age_days > 0 else None

    for path in files:
        if cutoff is not None and path.resolve() not in keep_resolved and path.stat().st_mtime < cutoff:
            try:
                path.unlink()
                removed.append(path)
                continue
            except OSError:
                pass
        remaining.append(path)

    if max_mb <= 0:
        return removed

    limit_bytes = max_mb * 1024 * 1024
    total_size = sum(p.stat().st_size for p in remaining)
    for path in remaining:
        if total_size <= limit_bytes:
            break
        if path.resolve() in keep_resolved:
            continue
        size = path.stat().st_size
        try:
            path.unlink()
            total_size -= size
            removed.append(path)
        except OSError:
            continue
    return removed


def delete_task_videos(video_dir: Path, task_id: str) -> None:
    if not video_dir.is_dir():
        return
    for path in video_dir.glob(f"{task_id}_*.mp4"):
        try:
            path.unlink()
        except OSError:
            pass


def _pick_douyin_stream_url(item: dict[str, Any], quality: str) -> str | None:
    video = item.get("video") or {}
    target_h = QUALITY_HEIGHT[normalize_quality(quality)]
    bit_rates = video.get("bit_rate") or []
    candidates: list[tuple[int, str]] = []
    for br in bit_rates:
        if not isinstance(br, dict):
            continue
        play_addr = br.get("play_addr") or {}
        urls = play_addr.get("url_list") or []
        if not urls:
            continue
        height = int(play_addr.get("height") or br.get("height") or 0)
        candidates.append((height, urls[0].replace("playwm", "play")))

    if candidates:
        under_target = [c for c in candidates if 0 < c[0] <= target_h]
        if under_target:
            under_target.sort(key=lambda c: c[0], reverse=True)
            return under_target[0][1]
        candidates.sort(key=lambda c: abs(c[0] - target_h) if c[0] > 0 else 10**9)
        return candidates[0][1]

    play_urls = (video.get("play_addr") or {}).get("url_list") or []
    if play_urls:
        return play_urls[0].replace("playwm", "play")
    return None


def build_video_ytdlp_opts(
    output_dir: Path,
    quality: str,
    proxy: str | None,
    cookies_file: str,
    use_proxy: bool,
) -> dict[str, Any]:
    max_h = QUALITY_HEIGHT[normalize_quality(quality)]
    fmt = (
        f"bv*[height<={max_h}][ext=mp4]+ba[ext=m4a]/"
        f"b[height<={max_h}][ext=mp4]/"
        f"bv*[height<={max_h}]+ba/"
        f"b[height<={max_h}]/"
        "best[ext=mp4]/best"
    )
    opts: dict[str, Any] = {
        "format": fmt,
        "merge_output_format": "mp4",
        "outtmpl": str(output_dir / "%(id)s.%(ext)s"),
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
    }
    if use_proxy and proxy:
        opts["proxy"] = proxy
    if cookies_file and Path(cookies_file).is_file():
        opts["cookiefile"] = cookies_file
    return opts


def _find_downloaded_video(output_dir: Path) -> Path | None:
    ignore_exts = {".part", ".ytdl", ".json", ".vtt", ".srt"}
    candidates = [
        p
        for p in output_dir.iterdir()
        if p.is_file() and p.suffix.lower() not in ignore_exts and p.stat().st_size > 0
    ]
    if not candidates:
        return None
    mp4s = [p for p in candidates if p.suffix.lower() == ".mp4"]
    pool = mp4s or candidates
    return max(pool, key=lambda p: p.stat().st_size)


class VideoFetcher:
    """On-demand video downloader & LRU cache manager for Douyin and X."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._locks: dict[str, asyncio.Lock] = {}

    def _get_lock(self, key: str) -> asyncio.Lock:
        lock = self._locks.get(key)
        if lock is None:
            lock = asyncio.Lock()
            self._locks[key] = lock
        return lock

    def get_cached_path(self, task_id: str, quality: str) -> Path | None:
        path = build_video_cache_path(self.settings.video_dir, task_id, quality)
        if path.is_file() and path.stat().st_size > 0:
            os.utime(path, None)
            return path
        return None

    async def fetch_video(
        self,
        task_id: str,
        url: str,
        platform: str,
        quality: str | None = None,
        fallback_title: str = "",
        fallback_author: str = "",
        fallback_duration: int | None = None,
    ) -> VideoResult:
        if platform not in VIDEO_SUPPORTED_PLATFORMS:
            raise ValueError("当前视频预览与导出仅支持抖音和 X 平台")

        q = normalize_quality(quality, self.settings.default_video_quality)
        self.settings.ensure_dirs()
        target_path = build_video_cache_path(self.settings.video_dir, task_id, q)

        async with self._get_lock(f"{task_id}:{q}"):
            if target_path.is_file() and target_path.stat().st_size > 0:
                os.utime(target_path, None)
                return VideoResult(
                    path=target_path,
                    title=fallback_title or "未命名视频",
                    author=fallback_author or "未知作者",
                    url=url,
                    platform=platform,
                    quality=q,
                    duration=fallback_duration,
                    size_bytes=target_path.stat().st_size,
                )

            if platform == "douyin":
                result = await self._fetch_douyin(url, target_path, q)
            else:
                result = await asyncio.to_thread(
                    self._fetch_via_ytdlp, url, platform, target_path, q
                )

            prune_video_cache(
                self.settings.video_dir,
                self.settings.video_cache_max_mb,
                keep={target_path},
                max_age_days=self.settings.video_cache_ttl_days,
            )
            return result

    async def _fetch_douyin(
        self, url: str, target_path: Path, quality: str
    ) -> VideoResult:
        headers = {"User-Agent": MOBILE_UA, "Referer": "https://www.douyin.com/"}
        final_url = url
        try:
            async with httpx.AsyncClient(
                follow_redirects=True, timeout=60.0, headers=headers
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
                        stream_url = _pick_douyin_stream_url(item, quality)
                        if stream_url:
                            tmp_path = target_path.with_suffix(".tmp")
                            async with client.stream("GET", stream_url) as media_resp:
                                media_resp.raise_for_status()
                                content_type = media_resp.headers.get(
                                    "content-type", ""
                                ).lower()
                                if content_type.startswith("text/html"):
                                    raise RuntimeError("抖音返回了非视频页面")
                                with tmp_path.open("wb") as fp:
                                    async for chunk in media_resp.aiter_bytes():
                                        fp.write(chunk)
                            if tmp_path.stat().st_size > 0:
                                tmp_path.replace(target_path)
                                title = (
                                    item.get("desc") or f"抖音视频_{aweme_id}"
                                ).strip()
                                author = (
                                    (item.get("author") or {}).get("nickname")
                                    or "抖音用户"
                                ).strip()
                                duration_ms = item.get("duration") or 0
                                return VideoResult(
                                    path=target_path,
                                    title=title,
                                    author=author,
                                    url=f"https://www.douyin.com/video/{aweme_id}",
                                    platform="douyin",
                                    quality=quality,
                                    duration=int(duration_ms / 1000)
                                    if duration_ms
                                    else None,
                                    size_bytes=target_path.stat().st_size,
                                )
                            tmp_path.unlink(missing_ok=True)
        except Exception:
            target_path.with_suffix(".tmp").unlink(missing_ok=True)

        return await asyncio.to_thread(
            self._fetch_via_ytdlp, final_url, "douyin", target_path, quality
        )

    def _fetch_via_ytdlp(
        self, url: str, platform: str, target_path: Path, quality: str
    ) -> VideoResult:
        work_dir = self.settings.temp_dir / f"video_{uuid.uuid4().hex[:10]}"
        work_dir.mkdir(parents=True, exist_ok=True)
        try:
            use_proxy = platform == "x"
            opts = build_video_ytdlp_opts(
                output_dir=work_dir,
                quality=quality,
                proxy=self.settings.proxy_url,
                cookies_file=self.settings.cookies_file,
                use_proxy=use_proxy,
            )
            try:
                with yt_dlp.YoutubeDL(opts) as ydl:
                    info = ydl.extract_info(url, download=True)
            except yt_dlp.utils.DownloadError as exc:
                raise RuntimeError(f"视频下载失败: {exc}") from exc

            if not info:
                raise RuntimeError("未能获取到视频信息")

            downloaded = _find_downloaded_video(work_dir)
            if not downloaded:
                raise RuntimeError("未能下载到可用的视频文件")

            target_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(downloaded), str(target_path))

            title = (info.get("title") or "未命名视频").strip()
            author = (info.get("uploader") or info.get("channel") or "未知作者").strip()
            duration = info.get("duration")
            webpage_url = info.get("webpage_url") or url
            return VideoResult(
                path=target_path,
                title=title,
                author=author,
                url=webpage_url,
                platform=platform,
                quality=quality,
                duration=int(duration) if duration else None,
                size_bytes=target_path.stat().st_size,
            )
        finally:
            shutil.rmtree(work_dir, ignore_errors=True)
