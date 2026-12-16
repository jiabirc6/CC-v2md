from datetime import datetime
from pathlib import Path
from app.summarizer.markdown_builder import sanitize_filename


def export_markdown_to_dir(export_dir: Path, title: str, markdown: str) -> Path:
    export_dir.mkdir(parents=True, exist_ok=True)
    date_prefix = datetime.now().strftime("%Y-%m-%d")
    safe_title = sanitize_filename(title)
    target = export_dir / f"{date_prefix}-{safe_title}.md"
    target.write_text(markdown, encoding="utf-8")
    return target
