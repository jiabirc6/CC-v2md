from pathlib import Path
import pytest

from app.config import Settings
from app.extractor.base import MediaInfo
from app.pipeline.runner import PipelineRunner
from app.storage.db import TaskStore


class FakeExtractor:
    async def extract(self, url: str, platform: str, work_dir: Path) -> MediaInfo:
        return MediaInfo(
            title="模拟视频",
            author="模拟作者",
            platform=platform,
            url=url,
            duration=60,
            subtitles_text="这是字幕文本内容。",
        )


class FailingLLM:
    async def summarize(self, media: MediaInfo, transcript: str) -> str:
        raise RuntimeError("LLM timeout")


@pytest.mark.asyncio
async def test_pipeline_falls_back_to_partial_when_llm_fails(tmp_path: Path):
    settings = Settings(_env_file=None, data_dir=tmp_path / "data", temp_dir=tmp_path / "tmp")
    settings.ensure_dirs()
    store = TaskStore(settings.db_path)
    runner = PipelineRunner(
        settings=settings,
        store=store,
        extractor_factory=lambda p, s: FakeExtractor(),
        llm_client=FailingLLM(),
    )
    task_id = store.create_task("https://youtu.be/abc", "https://youtu.be/abc", "youtube")
    await runner.run_task(task_id)

    task = store.get_task(task_id)
    assert task["status"] == "partial"
    assert "这是字幕文本内容" in task["markdown"]
    assert "LLM timeout" in task["error_message"]
