import asyncio
from contextlib import asynccontextmanager
import hashlib
import hmac
from pathlib import Path
from fastapi import Body, Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.config import Settings, get_settings
from app.extractor.url_parser import parse_video_input
from app.pipeline.runner import PipelineRunner
from app.storage.db import TaskStore
from app.storage.exporter import export_markdown_to_dir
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


def _make_auth_token(password: str) -> str:
    return hashlib.sha256(f"cc-v2md:{password}".encode("utf-8")).hexdigest()


def create_app(
    settings: Settings | None = None, start_background_tasks: bool = True
) -> FastAPI:
    cfg = settings or get_settings()
    cfg.ensure_dirs()
    store = TaskStore(cfg.db_path)
    runner = PipelineRunner(cfg, store)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if not check_ffmpeg():
            print("[WARN] 未检测到 ffmpeg，音频类视频转写将不可用，请安装 ffmpeg 并加入 PATH")
        yield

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

    @app.delete("/api/tasks/{task_id}", dependencies=[Depends(require_auth)])
    async def delete_task(task_id: str):
        if not store.delete_task(task_id):
            raise HTTPException(status_code=404, detail="任务不存在")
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
