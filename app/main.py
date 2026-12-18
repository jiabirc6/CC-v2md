import asyncio
from contextlib import asynccontextmanager
import hashlib
import hmac
from pathlib import Path
from urllib.parse import quote
from fastapi import Body, Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.config import Settings, get_settings
from app.extractor.url_parser import parse_video_input
from app.extractor.video_fetcher import (
    VIDEO_SUPPORTED_PLATFORMS,
    VideoFetcher,
    delete_task_videos,
    normalize_quality,
    prune_video_cache,
)
from app.pipeline.runner import PipelineRunner
from app.storage.db import TaskStore
from app.storage.exporter import export_markdown_to_dir
from app.summarizer.markdown_builder import sanitize_filename
from app.transcriber.audio import check_ffmpeg

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
AUTH_COOKIE_NAME = "cc_v2md_token"
VALID_STYLES = frozenset({"standard", "ai_feed", "polish", "transcript_only"})


class CreateTaskRequest(BaseModel):
    input: str
    style: str = "standard"


class ResummarizeRequest(BaseModel):
    style: str = "standard"


class AuthRequest(BaseModel):
    password: str


class VideoResolveRequest(BaseModel):
    input: str
    quality: str | None = None


class VideoPrepareRequest(BaseModel):
    quality: str | None = None


class TranscribeRequest(BaseModel):
    style: str = "standard"


def _make_auth_token(password: str) -> str:
    return hashlib.sha256(f"cc-v2md:{password}".encode("utf-8")).hexdigest()


def create_app(
    settings: Settings | None = None,
    start_background_tasks: bool = True,
    video_fetcher: VideoFetcher | None = None,
) -> FastAPI:
    cfg = settings or get_settings()
    cfg.ensure_dirs()
    store = TaskStore(cfg.db_path)
    runner = PipelineRunner(cfg, store)
    fetcher = video_fetcher or VideoFetcher(cfg)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if not check_ffmpeg():
            print("[WARN] 未检测到 ffmpeg，音频类视频转写将不可用，请安装 ffmpeg 并加入 PATH")
        prune_video_cache(
            cfg.video_dir,
            cfg.video_cache_max_mb,
            max_age_days=cfg.video_cache_ttl_days,
        )

        async def _periodic_video_cleanup() -> None:
            while True:
                await asyncio.sleep(6 * 3600)
                prune_video_cache(
                    cfg.video_dir,
                    cfg.video_cache_max_mb,
                    max_age_days=cfg.video_cache_ttl_days,
                )

        cleanup_task = (
            asyncio.create_task(_periodic_video_cleanup())
            if start_background_tasks
            else None
        )
        try:
            yield
        finally:
            if cleanup_task:
                cleanup_task.cancel()
                try:
                    await cleanup_task
                except asyncio.CancelledError:
                    pass

    app = FastAPI(title="cc-v2md", lifespan=lifespan)

    def _is_authenticated(request: Request) -> bool:
        if not cfg.access_password:
            return True
        expected = _make_auth_token(cfg.access_password)
        token = request.cookies.get(AUTH_COOKIE_NAME) or ""
        return bool(token) and hmac.compare_digest(token, expected)

    def require_auth(request: Request) -> None:
        if not _is_authenticated(request):
            raise HTTPException(status_code=401, detail="需要访问口令")

    @app.get("/api/health")
    async def health(request: Request):
        return {
            "status": "ok",
            "ffmpeg": check_ffmpeg(),
            "export_dir": cfg.export_dir,
            "auth_required": bool(cfg.access_password),
            "authenticated": _is_authenticated(request),
            "video_platforms": sorted(VIDEO_SUPPORTED_PLATFORMS),
            "default_video_quality": normalize_quality(cfg.default_video_quality),
            "video_cache_max_mb": cfg.video_cache_max_mb,
            "video_cache_ttl_days": cfg.video_cache_ttl_days,
        }

    @app.post("/api/auth")
    async def authenticate(req: AuthRequest, response: Response):
        if not cfg.access_password:
            return {"ok": True}
        if not hmac.compare_digest(req.password, cfg.access_password):
            raise HTTPException(status_code=401, detail="访问口令错误")
        response.set_cookie(
            key=AUTH_COOKIE_NAME,
            value=_make_auth_token(cfg.access_password),
            httponly=True,
            samesite="lax",
            max_age=30 * 24 * 3600,
        )
        return {"ok": True}

    @app.post("/api/tasks", status_code=201, dependencies=[Depends(require_auth)])
    async def create_task(req: CreateTaskRequest):
        try:
            parsed = parse_video_input(req.input)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        style = req.style if req.style in VALID_STYLES else "standard"
        task_id = store.create_task(req.input, parsed.url, parsed.platform, style=style)
        if start_background_tasks:
            asyncio.create_task(runner.run_task(task_id))
        return store.get_task(task_id)

    @app.get("/api/tasks", dependencies=[Depends(require_auth)])
    async def list_tasks():
        return store.list_tasks()

    @app.get("/api/tasks/{task_id}", dependencies=[Depends(require_auth)])
    async def get_task(task_id: str):
        task = store.get_task(task_id)
        if not task:
            raise HTTPException(status_code=404, detail="任务不存在")
        return task

    @app.get("/api/tasks/{task_id}/events", dependencies=[Depends(require_auth)])
    async def task_events(task_id: str):
        if not store.get_task(task_id):
            raise HTTPException(status_code=404, detail="任务不存在")
        return StreamingResponse(
            runner.subscribe(task_id), media_type="text/event-stream"
        )

    @app.post("/api/tasks/{task_id}/resummarize", dependencies=[Depends(require_auth)])
    async def resummarize(
        task_id: str, req: ResummarizeRequest | None = Body(default=None)
    ):
        style = req.style if (req and req.style in VALID_STYLES) else "standard"
        try:
            return await runner.resummarize_task(task_id, style=style)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/tasks/{task_id}/export", dependencies=[Depends(require_auth)])
    async def export_task(task_id: str):
        task = store.get_task(task_id)
        if not task or not task.get("markdown"):
            raise HTTPException(status_code=400, detail="无可导出的 Markdown 内容")
        if not cfg.export_dir:
            raise HTTPException(status_code=400, detail="未在 .env 中配置 EXPORT_DIR")
        path = export_markdown_to_dir(
            Path(cfg.export_dir), task["title"] or task["id"], task["markdown"]
        )
        return {"exported_path": str(path)}

    @app.post("/api/video/resolve", status_code=201, dependencies=[Depends(require_auth)])
    async def resolve_video(req: VideoResolveRequest):
        try:
            parsed = parse_video_input(req.input)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if parsed.platform not in VIDEO_SUPPORTED_PLATFORMS:
            raise HTTPException(
                status_code=400,
                detail="当前视频预览与导出仅支持抖音和 X 平台",
            )
        quality = normalize_quality(req.quality, cfg.default_video_quality)
        task_id = store.create_task(
            req.input,
            parsed.url,
            parsed.platform,
            style="standard",
            status="video_only",
            stage_message="仅视频模式（按需加载）",
        )
        store.update_task(task_id, video_quality=quality)
        return store.get_task(task_id)

    @app.post("/api/tasks/{task_id}/video/prepare", dependencies=[Depends(require_auth)])
    async def prepare_video(
        task_id: str, req: VideoPrepareRequest | None = Body(default=None)
    ):
        task = store.get_task(task_id)
        if not task:
            raise HTTPException(status_code=404, detail="任务不存在")
        if task["platform"] not in VIDEO_SUPPORTED_PLATFORMS:
            raise HTTPException(
                status_code=400,
                detail="当前视频预览与导出仅支持抖音和 X 平台",
            )
        quality = normalize_quality(
            req.quality if req else None, cfg.default_video_quality
        )
        try:
            result = await fetcher.fetch_video(
                task_id=task_id,
                url=task["url"],
                platform=task["platform"],
                quality=quality,
                fallback_title=task.get("title") or "",
                fallback_author=task.get("author") or "",
                fallback_duration=task.get("duration"),
            )
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        update_fields: dict = {
            "video_path": result.path.name,
            "video_quality": result.quality,
            "video_size": result.size_bytes,
        }
        if not task.get("title") and result.title:
            update_fields["title"] = result.title
        if not task.get("author") and result.author:
            update_fields["author"] = result.author
        if not task.get("duration") and result.duration:
            update_fields["duration"] = result.duration
        if result.url and result.url != task["url"]:
            update_fields["url"] = result.url
        store.update_task(task_id, **update_fields)
        updated = store.get_task(task_id)
        return {
            "ready": True,
            "quality": result.quality,
            "size_bytes": result.size_bytes,
            "stream_url": f"/api/tasks/{task_id}/video/stream?quality={result.quality}",
            "download_url": f"/api/tasks/{task_id}/video/download?quality={result.quality}",
            "task": updated,
        }

    @app.get("/api/tasks/{task_id}/video/stream", dependencies=[Depends(require_auth)])
    async def stream_video(task_id: str, quality: str | None = Query(default=None)):
        task = store.get_task(task_id)
        if not task:
            raise HTTPException(status_code=404, detail="任务不存在")
        if task["platform"] not in VIDEO_SUPPORTED_PLATFORMS:
            raise HTTPException(
                status_code=400,
                detail="当前视频预览与导出仅支持抖音和 X 平台",
            )
        q = normalize_quality(
            quality or task.get("video_quality"), cfg.default_video_quality
        )
        path = fetcher.get_cached_path(task_id, q)
        if not path:
            raise HTTPException(status_code=404, detail="视频尚未加载，请先点击加载视频")
        return FileResponse(path=path, media_type="video/mp4")

    @app.get("/api/tasks/{task_id}/video/download", dependencies=[Depends(require_auth)])
    async def download_video(task_id: str, quality: str | None = Query(default=None)):
        task = store.get_task(task_id)
        if not task:
            raise HTTPException(status_code=404, detail="任务不存在")
        if task["platform"] not in VIDEO_SUPPORTED_PLATFORMS:
            raise HTTPException(
                status_code=400,
                detail="当前视频预览与导出仅支持抖音和 X 平台",
            )
        q = normalize_quality(
            quality or task.get("video_quality"), cfg.default_video_quality
        )
        path = fetcher.get_cached_path(task_id, q)
        if not path:
            try:
                result = await fetcher.fetch_video(
                    task_id=task_id,
                    url=task["url"],
                    platform=task["platform"],
                    quality=q,
                    fallback_title=task.get("title") or "",
                    fallback_author=task.get("author") or "",
                    fallback_duration=task.get("duration"),
                )
                path = result.path
                store.update_task(
                    task_id,
                    video_path=result.path.name,
                    video_quality=result.quality,
                    video_size=result.size_bytes,
                    title=task.get("title") or result.title,
                    author=task.get("author") or result.author,
                    duration=task.get("duration") or result.duration,
                )
                task = store.get_task(task_id) or task
            except Exception as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc

        base_name = sanitize_filename(task.get("title") or task_id)
        filename = f"{base_name}_{q}.mp4"
        encoded = quote(filename, safe="")
        headers = {
            "Content-Disposition": f"attachment; filename=\"video_{task_id}_{q}.mp4\"; filename*=UTF-8''{encoded}"
        }
        return FileResponse(path=path, media_type="video/mp4", headers=headers)

    @app.post("/api/tasks/{task_id}/transcribe", dependencies=[Depends(require_auth)])
    async def transcribe_existing_task(
        task_id: str, req: TranscribeRequest | None = Body(default=None)
    ):
        task = store.get_task(task_id)
        if not task:
            raise HTTPException(status_code=404, detail="任务不存在")
        style = (
            req.style if (req and req.style in VALID_STYLES) else (task.get("style") or "standard")
        )
        store.update_task(
            task_id,
            style=style,
            status="pending",
            stage_message="等待处理",
            error_message="",
        )
        if start_background_tasks:
            asyncio.create_task(runner.run_task(task_id))
        return store.get_task(task_id)

    @app.delete("/api/tasks/{task_id}", dependencies=[Depends(require_auth)])
    async def delete_task(task_id: str):
        if not store.delete_task(task_id):
            raise HTTPException(status_code=404, detail="任务不存在")
        delete_task_videos(cfg.video_dir, task_id)
        return {"deleted": True}

    if WEB_DIR.is_dir():
        app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")

        @app.get("/")
        async def index():
            return FileResponse(WEB_DIR / "index.html")

    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn

    s = get_settings()
    uvicorn.run("app.main:app", host=s.host, port=s.port, reload=True)
