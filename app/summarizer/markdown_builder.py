from datetime import datetime
import re
from app.extractor.base import MediaInfo


def sanitize_filename(name: str, max_len: int = 80) -> str:
    cleaned = re.sub(r'[\\/:*?"<>|\r\n]+', "_", (name or "video").strip())
    return cleaned[:max_len].strip() or "video"


def _format_duration(seconds: int | None) -> str:
    if not seconds:
        return "未知"
    mins, secs = divmod(seconds, 60)
    hours, mins = divmod(mins, 60)
    if hours:
        return f"{hours:02d}:{mins:02d}:{secs:02d}"
    return f"{mins:02d}:{secs:02d}"


def build_markdown(
    media: MediaInfo, transcript: str, summary: str | None
) -> str:
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    safe_title = media.title.replace('"', '\\"')
    safe_author = media.author.replace('"', '\\"')
    duration_str = _format_duration(media.duration)

    frontmatter = "\n".join([
        "---",
        f'title: "{safe_title}"',
        f'author: "{safe_author}"',
        f"platform: {media.platform}",
        f'source_url: "{media.url}"',
        f"duration: {duration_str}",
        f'created_at: "{now_str}"',
        "tags: [video-note, video2md]",
        "---",
    ])

    body = (
        summary.strip()
        if summary and summary.strip()
        else "> [!NOTE]\n> AI 整理未完成或已跳过，以下为原始转写逐字稿，可稍后点击“重新整理”。"
    )

    return (
        f"{frontmatter}\n\n"
        f"# {media.title}\n\n"
        f"- **作者**: {media.author} | **平台**: {media.platform} | **时长**: {duration_str}\n"
        f"- **原链接**: {media.url}\n\n"
        f"{body}\n\n"
        f"---\n\n"
        f"## 完整逐字稿\n\n"
        f"{transcript.strip()}\n"
    )
