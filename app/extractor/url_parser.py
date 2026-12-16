from dataclasses import dataclass
import re
from urllib.parse import urlparse

URL_PATTERN = re.compile(r"https?://[^\s<>\"'\]）)】，。！？]+", re.IGNORECASE)

PLATFORM_DOMAINS: dict[str, tuple[str, ...]] = {
    "douyin": ("douyin.com", "iesdouyin.com"),
    "youtube": ("youtube.com", "youtu.be"),
    "x": ("x.com", "twitter.com", "t.co"),
    "bilibili": ("bilibili.com", "b23.tv"),
}


@dataclass(frozen=True)
class ParsedLink:
    """Extracted video URL and its detected platform."""

    url: str
    platform: str


def detect_platform(url: str) -> str:
    """Identify the video platform from the URL hostname."""
    host = (urlparse(url).hostname or "").lower()
    for platform, domains in PLATFORM_DOMAINS.items():
        if any(host == d or host.endswith(f".{d}") for d in domains):
            return platform
    return "generic"


def parse_video_input(raw_text: str) -> ParsedLink:
    """Extract the first valid URL from raw share text and classify its platform."""
    match = URL_PATTERN.search(raw_text or "")
    if not match:
        raise ValueError("未识别到有效的视频链接，请检查输入内容")
    url = match.group(0).rstrip(".,;:!?")
    return ParsedLink(url=url, platform=detect_platform(url))
