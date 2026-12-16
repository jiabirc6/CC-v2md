from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
import re


@dataclass
class MediaInfo:
    title: str
    author: str
    platform: str
    url: str
    duration: int | None = None
    subtitles_text: str | None = None
    audio_path: Path | None = None


_TIMESTAMP_RE = re.compile(r"^\d{2}:\d{2}[:.]\d{2,3}.*-->.*$")
_TAG_RE = re.compile(r"<[^>]+>")
_INDEX_RE = re.compile(r"^\d+$")


def clean_subtitle_text(raw: str) -> str:
    """Strip VTT/SRT headers, timestamps, tags, and consecutive duplicate lines."""
    lines: list[str] = []
    seen_last = ""
    for raw_line in raw.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith(("WEBVTT", "Kind:", "Language:")) or line == "NOTE" or line.startswith(("NOTE ", "NOTE\t")):
            continue
        if _TIMESTAMP_RE.match(line) or _INDEX_RE.match(line):
            continue
        line = _TAG_RE.sub("", line).strip()
        if not line or line == seen_last:
            continue
        lines.append(line)
        seen_last = line
    return "\n".join(lines)


class BaseExtractor(ABC):
    @abstractmethod
    async def extract(self, url: str, platform: str, work_dir: Path) -> MediaInfo:
        """Extract subtitles or audio file along with metadata."""
