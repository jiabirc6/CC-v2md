import asyncio
from collections import defaultdict
import json
from pathlib import Path
import shutil
from typing import AsyncGenerator, Callable

from app.auth.security import SecretBox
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

DEFAULT_GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai"
DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"
DEFAULT_ASR_BASE_URL = "https://api.siliconflow.cn/v1"
DEFAULT_ASR_MODEL = "FunAudioLLM/SenseVoiceSmall"


def resolve_effective_settings(
    base_settings: Settings,
    user: dict | None,
    user_settings: dict | None,
    secret_box: SecretBox | None,
    *,
    allow_server_fallback: bool = False,
) -> Settings:
    """Build a per-user Settings copy. Uses server default only for admin opt-in or consumed trial quota."""
    if not user:
        return base_settings
    if user.get("role") == "admin" and user_settings and user_settings.get("use_server_default"):
        return base_settings
    if allow_server_fallback:
        return base_settings

    raw = user_settings or {}
    llm_key = secret_box.decrypt(raw.get("llm_api_key_enc") or "") if secret_box else ""
    asr_key = secret_box.decrypt(raw.get("asr_api_key_enc") or "") if secret_box else ""
    provider = (raw.get("asr_provider") or "gemini").strip().lower()
    if provider not in ("gemini", "api"):
        provider = "gemini"

    llm_base = (raw.get("llm_base_url") or "").strip()
    llm_model = (raw.get("llm_model") or "").strip()
    asr_base = (raw.get("asr_base_url") or "").strip()
    asr_model = (raw.get("asr_model") or "").strip()

    if provider == "gemini":
        llm_base = llm_base or DEFAULT_GEMINI_BASE_URL
        llm_model = llm_model or DEFAULT_GEMINI_MODEL
        asr_key = llm_key
    else:
        asr_base = asr_base or DEFAULT_ASR_BASE_URL
        asr_model = asr_model or DEFAULT_ASR_MODEL

    return base_settings.model_copy(
        update={
            "asr_provider": provider,
            "llm_base_url": llm_base,
            "llm_api_key": llm_key,
            "llm_model": llm_model,
            "asr_base_url": asr_base,
            "asr_api_key": asr_key,
            "asr_model": asr_model,
        }
    )


def has_usable_api_config(
    base_settings: Settings,
    user: dict | None,
    user_settings: dict | None,
    secret_box: SecretBox | None,
) -> bool:
    eff = resolve_effective_settings(base_settings, user, user_settings, secret_box)
    if eff.asr_provider == "gemini":
        return bool(eff.llm_api_key)
    return bool(eff.asr_api_key or eff.llm_api_key)


class PipelineRunner:
    def __init__(
        self,
        settings: Settings,
        store: TaskStore,
        extractor_factory: Callable = get_extractor,
        asr_client: ASRClient | None = None,
        llm_client: LLMClient | None = None,
        secret_box: SecretBox | None = None,
    ) -> None:
        self.settings = settings
        self.store = store
        self.extractor_factory = extractor_factory
        self._injected_asr_client = asr_client
        self._injected_llm_client = llm_client
        self.secret_box = secret_box
        self._subscribers: dict[str, list[asyncio.Queue[dict]]] = defaultdict(list)

    def _get_task_settings(
        self, task: dict, *, allow_server_fallback: bool | None = None
    ) -> Settings:
        user_id = (task.get("user_id") or "").strip()
        if not user_id:
            return self.settings
        user = self.store.get_user_by_id(user_id)
        if not user:
            raise RuntimeError("任务所属用户不存在")
        user_settings = self.store.get_user_settings(user_id)
        use_fallback = (
            bool(task.get("used_server_quota"))
            if allow_server_fallback is None
            else allow_server_fallback
        )
        return resolve_effective_settings(
            self.settings,
            user,
            user_settings,
            self.secret_box,
            allow_server_fallback=use_fallback,
        )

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
            eff_settings = self._get_task_settings(task)
            asr_client = self._injected_asr_client or ASRClient(eff_settings)
            llm_client = self._injected_llm_client or LLMClient(eff_settings)

            style = (task.get("style") or "standard").strip()
            if (task.get("user_id") or "").strip():
                if eff_settings.asr_provider == "gemini" and not eff_settings.llm_api_key:
                    raise RuntimeError("请先在右上角「模型配置」中填写你的 API Key")
                if (
                    eff_settings.asr_provider == "api"
                    and not eff_settings.asr_api_key
                    and not eff_settings.llm_api_key
                ):
                    raise RuntimeError("请先在右上角「模型配置」中填写你的 API Key")

            self._emit(task_id, "extracting", "正在解析视频链接与媒体信息...")
            extractor = self.extractor_factory(task["platform"], eff_settings)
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
                    min(eff_settings.max_audio_mb, 10)
                    if (eff_settings.asr_provider or "").strip().lower() == "gemini"
                    else eff_settings.max_audio_mb
                )
                chunks = await prepare_audio_chunks(
                    media.audio_path, work_dir, max_mb=max_mb
                )
                transcript = await asr_client.transcribe_chunks(chunks)

            self.store.update_task(task_id, transcript=transcript)

            summary: str | None = None
            llm_error = ""
            if style == "transcript_only":
                self._emit(task_id, "summarizing", "纯逐字稿模式，跳过 AI 总结...")
                summary = "> 仅提取纯逐字稿模式，已跳过 AI 总结。"
            else:
                self._emit(task_id, "summarizing", "正在调用 AI 整理为结构化 Markdown...")
                try:
                    if style == "standard":
                        summary = await llm_client.summarize(media, transcript)
                    else:
                        summary = await llm_client.summarize(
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
            if task.get("used_server_quota") and (task.get("user_id") or "").strip():
                self.store.refund_free_quota(task["user_id"])
                self.store.update_task(
                    task_id, error_message=str(exc), used_server_quota=0
                )
            else:
                self.store.update_task(task_id, error_message=str(exc))
            self._emit(task_id, "failed", f"处理失败: {exc}", done=True)
        finally:
            shutil.rmtree(work_dir, ignore_errors=True)

    async def resummarize_task(
        self,
        task_id: str,
        style: str = "standard",
        *,
        allow_server_fallback: bool = False,
    ) -> dict:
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
        eff_settings = self._get_task_settings(
            task, allow_server_fallback=allow_server_fallback
        )
        llm_client = self._injected_llm_client or LLMClient(eff_settings)
        if style == "transcript_only":
            summary = "> 仅提取纯逐字稿模式，已跳过 AI 总结。"
        elif style == "standard":
            summary = await llm_client.summarize(media, task["transcript"])
        else:
            summary = await llm_client.summarize(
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
