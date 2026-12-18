import asyncio
from collections import defaultdict
import json
from pathlib import Path
import shutil
from typing import AsyncGenerator, Callable

from app.config import Settings
from app.extractor import get_extractor
from app.extractor.base import MediaInfo
from app.extractor.video_fetcher import (
    build_video_cache_path,
    normalize_quality,
    prune_video_cache,
)
from app.storage.db import TaskStore
from app.storage.exporter import export_markdown_to_dir
from app.summarizer.llm_client import LLMClient
from app.summarizer.markdown_builder import build_markdown
from app.transcriber.asr_client import ASRClient
from app.transcriber.audio import prepare_audio_chunks


class PipelineRunner:
    def __init__(
        self,
        settings: Settings,
        store: TaskStore,
        extractor_factory: Callable = get_extractor,
        asr_client: ASRClient | None = None,
        llm_client: LLMClient | None = None,
    ) -> None:
        self.settings = settings
        self.store = store
        self.extractor_factory = extractor_factory
        self.asr_client = asr_client or ASRClient(settings)
        self.llm_client = llm_client or LLMClient(settings)
        self._subscribers: dict[str, list[asyncio.Queue[dict]]] = defaultdict(list)

    def _emit(self, task_id: str, status: str, message: str, done: bool = False) -> None:
        self.store.update_task(task_id, status=status, stage_message=message)
        event = {"status": status, "message": message, "done": done}
        for queue in self._subscribers.get(task_id, []):
            queue.put_nowait(event)

    async def subscribe(self, task_id: str) -> AsyncGenerator[str, None]:
        queue: asyncio.Queue[dict] = asyncio.Queue()
        self._subscribers[task_id].append(queue)
        try:
            current = self.store.get_task(task_id)
            if current:
                is_done = current["status"] in ("completed", "partial", "failed")
                yield f"data: {json.dumps({'status': current['status'], 'message': current['stage_message'], 'done': is_done}, ensure_ascii=False)}\n\n"
                if is_done:
                    return
            while True:
                event = await queue.get()
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
                if event.get("done"):
                    break
        finally:
            if queue in self._subscribers.get(task_id, []):
                self._subscribers[task_id].remove(queue)

    async def run_task(self, task_id: str) -> None:
        task = self.store.get_task(task_id)
        if not task:
            return
        work_dir = self.settings.temp_dir / task_id
        try:
            self._emit(task_id, "extracting", "正在解析视频链接与媒体信息...")
            extractor = self.extractor_factory(task["platform"], self.settings)
            media = await extractor.extract(task["url"], task["platform"], work_dir)
            update_fields: dict = {
                "title": media.title,
                "author": media.author,
                "duration": media.duration,
                "url": media.url,
            }
            if (
                task["platform"] == "douyin"
                and media.audio_path
                and media.audio_path.is_file()
                and media.audio_path.suffix.lower() == ".mp4"
            ):
                default_q = normalize_quality(self.settings.default_video_quality)
                cache_path = build_video_cache_path(
                    self.settings.video_dir, task_id, default_q
                )
                try:
                    cache_path.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(media.audio_path, cache_path)
                    prune_video_cache(
                        self.settings.video_dir,
                        self.settings.video_cache_max_mb,
                        keep={cache_path},
                        max_age_days=self.settings.video_cache_ttl_days,
                    )
                    update_fields["video_path"] = cache_path.name
                    update_fields["video_quality"] = default_q
                    update_fields["video_size"] = cache_path.stat().st_size
                except OSError:
                    pass
            self.store.update_task(task_id, **update_fields)

            if media.subtitles_text:
                transcript = media.subtitles_text
                self._emit(task_id, "transcribing", "已提取到原生字幕，跳过语音转写")
            else:
                self._emit(task_id, "transcribing", "正在提取音轨并进行语音转写...")
                if not media.audio_path:
                    raise RuntimeError("未获取到可用音频文件")
                max_mb = (
                    min(self.settings.max_audio_mb, 10)
                    if (self.settings.asr_provider or "").strip().lower() == "gemini"
                    else self.settings.max_audio_mb
                )
                chunks = await prepare_audio_chunks(
                    media.audio_path, work_dir, max_mb=max_mb
                )
                transcript = await self.asr_client.transcribe_chunks(chunks)

            self.store.update_task(task_id, transcript=transcript)

            style = (task.get("style") or "standard").strip()
            summary: str | None = None
            llm_error = ""
            if style == "transcript_only":
                self._emit(task_id, "summarizing", "纯逐字稿模式，跳过 AI 总结...")
                summary = "> 仅提取纯逐字稿模式，已跳过 AI 总结。"
            else:
                self._emit(task_id, "summarizing", "正在调用 AI 整理为结构化 Markdown...")
                try:
                    if style == "standard":
                        summary = await self.llm_client.summarize(media, transcript)
                    else:
                        summary = await self.llm_client.summarize(
                            media, transcript, style=style
                        )
                except Exception as exc:
                    llm_error = str(exc)

            markdown = build_markdown(media, transcript, summary)
            final_status = "completed" if summary else "partial"
            final_msg = "转换完成" if summary else f"已生成逐字稿（AI 整理失败: {llm_error}）"
            self.store.update_task(
                task_id,
                markdown=markdown,
                error_message=llm_error,
            )

            if self.settings.auto_export and self.settings.export_dir:
                export_markdown_to_dir(Path(self.settings.export_dir), media.title, markdown)

            self._emit(task_id, final_status, final_msg, done=True)
        except Exception as exc:
            self.store.update_task(task_id, error_message=str(exc))
            self._emit(task_id, "failed", f"处理失败: {exc}", done=True)
        finally:
            shutil.rmtree(work_dir, ignore_errors=True)

    async def resummarize_task(self, task_id: str, style: str = "standard") -> dict:
        task = self.store.get_task(task_id)
        if not task or not task.get("transcript"):
            raise ValueError("该任务没有可用于整理的逐字稿")
        media = MediaInfo(
            title=task["title"] or "未命名视频",
            author=task["author"] or "未知作者",
            platform=task["platform"],
            url=task["url"],
            duration=task.get("duration"),
        )
        if style == "transcript_only":
            summary = "> 仅提取纯逐字稿模式，已跳过 AI 总结。"
        elif style == "standard":
            summary = await self.llm_client.summarize(media, task["transcript"])
        else:
            summary = await self.llm_client.summarize(
                media, task["transcript"], style=style
            )
        markdown = build_markdown(media, task["transcript"], summary)
        self.store.update_task(
            task_id,
            style=style,
            markdown=markdown,
            status="completed",
            stage_message="重新整理完成",
            error_message="",
        )
        return self.store.get_task(task_id)
