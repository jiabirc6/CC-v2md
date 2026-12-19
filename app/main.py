import asyncio
from contextlib import asynccontextmanager
import hmac
from pathlib import Path
import re
import secrets
from urllib.parse import quote
import httpx
from fastapi import Body, Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.auth.security import (
    CaptchaStore,
    SecretBox,
    hash_password,
    hash_session_token,
    load_or_create_secret_key,
    mask_api_key,
    new_session_token,
    parse_invite_codes,
    validate_password_strength,
    validate_public_base_url,
    verify_password,
)
from app.config import Settings, get_settings
from app.extractor.url_parser import parse_video_input
from app.extractor.video_fetcher import (
    VIDEO_SUPPORTED_PLATFORMS,
    VideoFetcher,
    delete_task_videos,
    normalize_quality,
    prune_video_cache,
)
from app.pipeline.runner import (
    DEFAULT_ASR_BASE_URL,
    DEFAULT_ASR_MODEL,
    DEFAULT_GEMINI_BASE_URL,
    DEFAULT_GEMINI_MODEL,
    PipelineRunner,
    has_usable_api_config,
)
from app.storage.db import TaskStore
from app.storage.exporter import export_markdown_to_dir
from app.summarizer.markdown_builder import sanitize_filename
from app.transcriber.audio import check_ffmpeg

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
SESSION_COOKIE_NAME = "cc_v2md_session"
VALID_STYLES = frozenset({"standard", "ai_feed", "polish", "transcript_only"})
USERNAME_RE = re.compile(r"^[A-Za-z0-9_\-\u4e00-\u9fff]{2,32}$")


class CreateTaskRequest(BaseModel):
    input: str
    style: str = "standard"


class ResummarizeRequest(BaseModel):
    style: str = "standard"


class RegisterRequest(BaseModel):
    username: str
    password: str
    invite_code: str = ""
    captcha_id: str = ""
    captcha_code: str = ""


class LoginRequest(BaseModel):
    username: str
    password: str


class UserSettingsRequest(BaseModel):
    asr_provider: str = "gemini"
    llm_base_url: str = ""
    llm_api_key: str = ""
    llm_model: str = ""
    asr_base_url: str = ""
    asr_api_key: str = ""
    asr_model: str = ""
    clear_llm_key: bool = False
    clear_asr_key: bool = False
    use_server_default: bool = False


class AdminCreateUserRequest(BaseModel):
    username: str
    password: str
    role: str = "user"


class AdminUpdateUserRequest(BaseModel):
    is_active: bool | None = None
    new_password: str | None = None


class AdminRegistrationModeRequest(BaseModel):
    mode: str


def _generate_invite_code() -> str:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    p1 = "".join(secrets.choice(alphabet) for _ in range(4))
    p2 = "".join(secrets.choice(alphabet) for _ in range(4))
    return f"MEI-{p1}-{p2}"


class VideoResolveRequest(BaseModel):
    input: str
    quality: str | None = None


class VideoPrepareRequest(BaseModel):
    quality: str | None = None


class TranscribeRequest(BaseModel):
    style: str = "standard"


def _public_user(
    user: dict,
    configured: bool = False,
    *,
    free_quota_limit: int = 3,
    has_server_default: bool = False,
) -> dict:
    used = int(user.get("free_quota_used") or 0)
    limit = max(int(free_quota_limit), 0)
    remaining = max(limit - used, 0) if has_server_default else 0
    return {
        "id": user["id"],
        "username": user["username"],
        "role": user["role"],
        "is_active": bool(user["is_active"]),
        "created_at": user.get("created_at") or "",
        "last_login_at": user.get("last_login_at") or "",
        "configured": configured,
        "free_quota_used": used,
        "free_quota_limit": limit,
        "free_quota_remaining": remaining,
        "has_server_default": has_server_default,
        "disclaimer_accepted": bool(user.get("disclaimer_accepted_at")),
        "disclaimer_accepted_at": user.get("disclaimer_accepted_at") or "",
    }


def _masked_settings(
    user: dict,
    raw_settings: dict | None,
    secret_box: SecretBox,
    base_settings: Settings,
) -> dict:
    raw = raw_settings or {}
    llm_key = secret_box.decrypt(raw.get("llm_api_key_enc") or "")
    asr_key = secret_box.decrypt(raw.get("asr_api_key_enc") or "")
    provider = (raw.get("asr_provider") or "gemini").strip().lower()
    if provider not in ("gemini", "api"):
        provider = "gemini"
    use_default = bool(raw.get("use_server_default")) if user.get("role") == "admin" else False
    configured = has_usable_api_config(base_settings, user, raw_settings, secret_box)
    return {
        "asr_provider": provider,
        "llm_base_url": raw.get("llm_base_url") or (DEFAULT_GEMINI_BASE_URL if provider == "gemini" else ""),
        "llm_model": raw.get("llm_model") or (DEFAULT_GEMINI_MODEL if provider == "gemini" else ""),
        "has_llm_api_key": bool(llm_key),
        "llm_api_key_masked": mask_api_key(llm_key),
        "asr_base_url": raw.get("asr_base_url") or DEFAULT_ASR_BASE_URL,
        "asr_model": raw.get("asr_model") or DEFAULT_ASR_MODEL,
        "has_asr_api_key": bool(asr_key),
        "asr_api_key_masked": mask_api_key(asr_key),
        "use_server_default": use_default,
        "can_use_server_default": user.get("role") == "admin" and bool(base_settings.llm_api_key or base_settings.asr_api_key),
        "configured": configured,
        "updated_at": raw.get("updated_at") or "",
    }


def create_app(
    settings: Settings | None = None,
    start_background_tasks: bool = True,
    video_fetcher: VideoFetcher | None = None,
) -> FastAPI:
    cfg = settings or get_settings()
    cfg.ensure_dirs()
    store = TaskStore(cfg.db_path)
    master_key = load_or_create_secret_key(cfg.secret_key, cfg.data_dir)
    secret_box = SecretBox(master_key)
    runner = PipelineRunner(cfg, store, secret_box=secret_box)
    fetcher = video_fetcher or VideoFetcher(cfg)
    invite_codes = parse_invite_codes(cfg.invite_code)
    captcha_store = CaptchaStore()
    app_state_captcha = captcha_store

    # Bootstrap initial admin account from .env if no users exist yet
    initial_admin_pw = cfg.admin_password or cfg.access_password
    if store.count_users() == 0 and initial_admin_pw:
        admin_user = store.create_user(
            username=cfg.admin_username or "admin",
            password_hash=hash_password(initial_admin_pw),
            role="admin",
        )
        store.assign_orphan_tasks_to_user(admin_user["id"])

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
    app.state.captcha_store = app_state_captcha

    def _get_optional_user(request: Request) -> dict | None:
        raw_token = request.cookies.get(SESSION_COOKIE_NAME) or ""
        if not raw_token:
            return None
        return store.get_session_user(hash_session_token(raw_token))

    def require_user(request: Request) -> dict:
        user = _get_optional_user(request)
        if not user:
            raise HTTPException(status_code=401, detail="请先登录")
        return user

    def require_admin(user: dict = Depends(require_user)) -> dict:
        if user.get("role") != "admin":
            raise HTTPException(status_code=403, detail="需要管理员权限")
        return user

    def _get_owned_task(task_id: str, user: dict) -> dict:
        task = store.get_task(task_id)
        if not task or (task.get("user_id") or "") != user["id"]:
            raise HTTPException(status_code=404, detail="任务不存在")
        return task

    def _issue_session(response: Response, user: dict) -> None:
        raw_token, token_hash = new_session_token()
        store.create_session(token_hash, user["id"], ttl_days=cfg.session_ttl_days)
        store.touch_user_login(user["id"])
        response.set_cookie(
            key=SESSION_COOKIE_NAME,
            value=raw_token,
            httponly=True,
            samesite="lax",
            max_age=max(cfg.session_ttl_days, 1) * 24 * 3600,
        )

    def _user_configured(user: dict) -> bool:
        user_settings = store.get_user_settings(user["id"])
        return has_usable_api_config(cfg, user, user_settings, secret_box)

    def _has_server_default() -> bool:
        return bool(cfg.llm_api_key or cfg.asr_api_key)

    def _public_user_for(user: dict) -> dict:
        return _public_user(
            user,
            configured=_user_configured(user),
            free_quota_limit=cfg.default_free_quota,
            has_server_default=_has_server_default(),
        )

    def _consume_quota_if_needed(user: dict) -> int:
        """Return 1 if server free trial quota was consumed, 0 if using user's own config. Raises 400 if exhausted."""
        if _user_configured(user):
            return 0
        if (
            _has_server_default()
            and cfg.default_free_quota > 0
            and store.consume_free_quota(user["id"], cfg.default_free_quota)
        ):
            return 1
        if _has_server_default() and cfg.default_free_quota > 0:
            raise HTTPException(
                status_code=400,
                detail=f"{cfg.default_free_quota} 次免费试用额度已用完，请先在右上角「模型配置」中填写你自己的 API Key",
            )
        raise HTTPException(
            status_code=400,
            detail="请先在右上角「模型配置」中填写你自己的 API Key",
        )

    def _validate_username_password(username: str, password: str) -> tuple[str, str]:
        clean = (username or "").strip()
        if not USERNAME_RE.match(clean):
            raise HTTPException(
                status_code=400,
                detail="用户名需为 2-32 位字母、数字、中文、下划线或连字符",
            )
        if len(password or "") < 6:
            raise HTTPException(status_code=400, detail="密码长度至少 6 位")
        return clean, password

    def _registration_mode() -> str:
        raw = store.get_app_setting("registration_mode", "invite").strip().lower()
        return "open" if raw == "open" else "invite"

    @app.get("/api/health")
    async def health(request: Request):
        user = _get_optional_user(request)
        needs_bootstrap = store.count_users() == 0
        reg_mode = _registration_mode()
        invite_required = (not needs_bootstrap) and (reg_mode != "open")
        registration_open = (
            needs_bootstrap
            or reg_mode == "open"
            or bool(invite_codes)
            or store.has_available_invite_code()
        )
        return {
            "status": "ok",
            "ffmpeg": check_ffmpeg(),
            "export_dir": cfg.export_dir,
            "auth_required": True,
            "authenticated": bool(user),
            "needs_bootstrap": needs_bootstrap,
            "registration_mode": reg_mode,
            "invite_required": invite_required,
            "registration_open": registration_open,
            "user": _public_user_for(user) if user else None,
            "video_platforms": sorted(VIDEO_SUPPORTED_PLATFORMS),
            "default_video_quality": normalize_quality(cfg.default_video_quality),
            "video_cache_max_mb": cfg.video_cache_max_mb,
            "video_cache_ttl_days": cfg.video_cache_ttl_days,
        }

    # --- Auth APIs ---

    @app.get("/api/auth/captcha")
    async def get_captcha(response: Response):
        cid, _code, svg = captcha_store.create()
        response.headers["Cache-Control"] = "no-store, must-revalidate"
        return {"captcha_id": cid, "svg": svg}

    @app.post("/api/auth/register", status_code=201)
    async def register(req: RegisterRequest, response: Response):
        clean_name = (req.username or "").strip()
        if not USERNAME_RE.match(clean_name):
            raise HTTPException(
                status_code=400,
                detail="用户名需为 2-32 位字母、数字、中文、下划线或连字符",
            )
        try:
            validate_password_strength(req.password)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if not captcha_store.verify_and_consume(req.captcha_id, req.captcha_code):
            raise HTTPException(status_code=400, detail="验证码错误或已过期，请刷新重试")
        username, password = clean_name, req.password
        is_first_user = store.count_users() == 0
        reg_mode = _registration_mode()
        submitted_code = (req.invite_code or "").strip()

        if store.get_user_by_username(username):
            raise HTTPException(status_code=409, detail="该用户名已被注册")

        if not is_first_user and reg_mode != "open":
            matches_env = bool(submitted_code) and any(
                hmac.compare_digest(submitted_code, c) for c in invite_codes
            )
            if not matches_env:
                if not submitted_code:
                    raise HTTPException(status_code=403, detail="请填写邀请码")
                if not store.consume_invite_code(submitted_code, username):
                    if not invite_codes and not store.has_available_invite_code():
                        raise HTTPException(
                            status_code=403,
                            detail="邀请码无效或已被使用（请联系管理员生成新邀请码）",
                        )
                    raise HTTPException(status_code=403, detail="邀请码无效或已被使用")

        role = "admin" if is_first_user else "user"
        user = store.create_user(
            username=username,
            password_hash=hash_password(password),
            role=role,
        )
        if is_first_user:
            store.assign_orphan_tasks_to_user(user["id"])
        _issue_session(response, user)
        return {"ok": True, "user": _public_user_for(user)}

    @app.post("/api/auth/login")
    async def login(req: LoginRequest, response: Response):
        user = store.get_user_by_username(req.username or "")
        if not user or not verify_password(req.password or "", user["password_hash"]):
            raise HTTPException(status_code=401, detail="用户名或密码错误")
        if not user.get("is_active"):
            raise HTTPException(status_code=403, detail="该账号已被停用，请联系管理员")
        _issue_session(response, user)
        return {"ok": True, "user": _public_user_for(user)}

    @app.post("/api/auth/logout")
    async def logout(request: Request, response: Response):
        raw_token = request.cookies.get(SESSION_COOKIE_NAME) or ""
        if raw_token:
            store.delete_session(hash_session_token(raw_token))
        response.delete_cookie(SESSION_COOKIE_NAME)
        return {"ok": True}

    @app.get("/api/auth/me")
    async def auth_me(user: dict = Depends(require_user)):
        return _public_user_for(user)

    @app.post("/api/auth/accept-disclaimer")
    async def accept_disclaimer(user: dict = Depends(require_user)):
        store.accept_user_disclaimer(user["id"])
        refreshed = store.get_user_by_id(user["id"]) or user
        return {"ok": True, "user": _public_user_for(refreshed)}

    # --- Per-user Settings APIs ---

    @app.get("/api/user/settings")
    async def get_user_settings_api(user: dict = Depends(require_user)):
        raw = store.get_user_settings(user["id"])
        return _masked_settings(user, raw, secret_box, cfg)

    @app.put("/api/user/settings")
    async def update_user_settings_api(
        req: UserSettingsRequest, user: dict = Depends(require_user)
    ):
        provider = (req.asr_provider or "gemini").strip().lower()
        if provider not in ("gemini", "api"):
            raise HTTPException(status_code=400, detail="不支持的模型模式")

        try:
            llm_base_url = validate_public_base_url(req.llm_base_url)
            asr_base_url = validate_public_base_url(req.asr_base_url)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        existing = store.get_user_settings(user["id"]) or {}
        llm_key_enc = existing.get("llm_api_key_enc") or ""
        asr_key_enc = existing.get("asr_api_key_enc") or ""

        if req.clear_llm_key:
            llm_key_enc = ""
        elif req.llm_api_key.strip():
            llm_key_enc = secret_box.encrypt(req.llm_api_key.strip())

        if req.clear_asr_key:
            asr_key_enc = ""
        elif req.asr_api_key.strip():
            asr_key_enc = secret_box.encrypt(req.asr_api_key.strip())

        use_default = bool(req.use_server_default) if user.get("role") == "admin" else False

        updated = store.upsert_user_settings(
            user["id"],
            asr_provider=provider,
            llm_base_url=llm_base_url,
            llm_api_key_enc=llm_key_enc,
            llm_model=req.llm_model.strip(),
            asr_base_url=asr_base_url,
            asr_api_key_enc=asr_key_enc,
            asr_model=req.asr_model.strip(),
            use_server_default=use_default,
        )
        return _masked_settings(user, updated, secret_box, cfg)

    @app.post("/api/user/settings/test")
    async def test_user_settings_api(
        req: UserSettingsRequest, user: dict = Depends(require_user)
    ):
        existing = store.get_user_settings(user["id"]) or {}
        provider = (req.asr_provider or existing.get("asr_provider") or "gemini").strip().lower()

        if user.get("role") == "admin" and req.use_server_default:
            llm_base = cfg.llm_base_url
            llm_key = cfg.llm_api_key
            llm_model = cfg.llm_model
        else:
            try:
                llm_base = validate_public_base_url(
                    req.llm_base_url or existing.get("llm_base_url") or (DEFAULT_GEMINI_BASE_URL if provider == "gemini" else "")
                )
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
            llm_key = req.llm_api_key.strip() or secret_box.decrypt(
                existing.get("llm_api_key_enc") or ""
            )
            llm_model = req.llm_model.strip() or existing.get("llm_model") or (DEFAULT_GEMINI_MODEL if provider == "gemini" else "")

        if not llm_base or not llm_key or not llm_model:
            raise HTTPException(status_code=400, detail="请填写完整的 Base URL、API Key 和模型名")

        endpoint = f"{llm_base.rstrip('/')}/chat/completions"
        headers = {
            "Authorization": f"Bearer {llm_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": llm_model,
            "messages": [{"role": "user", "content": "回复 OK"}],
            "max_tokens": 8,
            "temperature": 0,
        }
        proxy = cfg.proxy_url if cfg.llm_use_proxy else None
        client_kwargs: dict = {"timeout": 20.0, "headers": headers}
        if proxy:
            client_kwargs["proxy"] = proxy
        try:
            async with httpx.AsyncClient(**client_kwargs) as client:
                resp = await client.post(endpoint, json=payload)
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=400, detail=f"连接失败：{exc}") from exc

        if resp.status_code >= 400:
            raise HTTPException(
                status_code=400,
                detail=f"接口返回错误 ({resp.status_code})：{resp.text[:240]}",
            )
        return {"ok": True, "message": f"连接成功！模型 {llm_model} 可用。"}

    # --- Admin APIs ---

    @app.get("/api/admin/registration")
    async def admin_get_registration(_admin: dict = Depends(require_admin)):
        return {
            "mode": _registration_mode(),
            "env_invite_configured": bool(invite_codes),
            "invite_codes": store.list_invite_codes(),
        }

    @app.put("/api/admin/registration")
    async def admin_set_registration(
        req: AdminRegistrationModeRequest, _admin: dict = Depends(require_admin)
    ):
        mode = (req.mode or "").strip().lower()
        if mode not in ("open", "invite"):
            raise HTTPException(status_code=400, detail="注册模式仅支持 open 或 invite")
        store.set_app_setting("registration_mode", mode)
        return {
            "mode": mode,
            "env_invite_configured": bool(invite_codes),
            "invite_codes": store.list_invite_codes(),
        }

    @app.post("/api/admin/invites", status_code=201)
    async def admin_generate_invite(admin: dict = Depends(require_admin)):
        for _ in range(10):
            candidate = _generate_invite_code()
            try:
                return store.create_invite_code(candidate, created_by=admin["username"])
            except Exception:
                continue
        raise HTTPException(status_code=500, detail="生成邀请码失败，请重试")

    @app.delete("/api/admin/invites/{code}")
    async def admin_delete_invite(code: str, _admin: dict = Depends(require_admin)):
        if not store.delete_invite_code(code):
            raise HTTPException(status_code=404, detail="邀请码不存在")
        return {"deleted": True}

    @app.get("/api/admin/users")
    async def admin_list_users(_admin: dict = Depends(require_admin)):
        users = store.list_users_with_stats()
        return [
            {
                "id": u["id"],
                "username": u["username"],
                "role": u["role"],
                "is_active": bool(u["is_active"]),
                "task_count": int(u.get("task_count") or 0),
                "free_quota_used": int(u.get("free_quota_used") or 0),
                "free_quota_limit": cfg.default_free_quota,
                "created_at": u.get("created_at") or "",
                "last_login_at": u.get("last_login_at") or "",
            }
            for u in users
        ]

    @app.post("/api/admin/users", status_code=201)
    async def admin_create_user(
        req: AdminCreateUserRequest, _admin: dict = Depends(require_admin)
    ):
        username, password = _validate_username_password(req.username, req.password)
        if store.get_user_by_username(username):
            raise HTTPException(status_code=409, detail="该用户名已存在")
        role = "admin" if req.role == "admin" else "user"
        created = store.create_user(
            username=username, password_hash=hash_password(password), role=role
        )
        return _public_user(created, configured=_user_configured(created))

    @app.patch("/api/admin/users/{user_id}")
    async def admin_update_user(
        user_id: str,
        req: AdminUpdateUserRequest,
        admin: dict = Depends(require_admin),
    ):
        target = store.get_user_by_id(user_id)
        if not target:
            raise HTTPException(status_code=404, detail="用户不存在")
        if req.is_active is False and user_id == admin["id"]:
            raise HTTPException(status_code=400, detail="不能停用当前登录的管理员账号")

        pw_hash: str | None = None
        if req.new_password is not None and req.new_password != "":
            if len(req.new_password) < 6:
                raise HTTPException(status_code=400, detail="新密码长度至少 6 位")
            pw_hash = hash_password(req.new_password)

        updated = store.update_user(
            user_id, is_active=req.is_active, password_hash=pw_hash
        )
        if req.is_active is False or pw_hash is not None:
            store.delete_user_sessions(user_id)
        return _public_user(updated, configured=_user_configured(updated))  # type: ignore[arg-type]

    # --- Tasks & Video APIs (per-user isolated) ---

    @app.post("/api/tasks", status_code=201)
    async def create_task(req: CreateTaskRequest, user: dict = Depends(require_user)):
        try:
            parsed = parse_video_input(req.input)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        used_quota = _consume_quota_if_needed(user)
        style = req.style if req.style in VALID_STYLES else "standard"
        task_id = store.create_task(
            req.input,
            parsed.url,
            parsed.platform,
            style=style,
            user_id=user["id"],
            used_server_quota=used_quota,
        )
        if start_background_tasks:
            asyncio.create_task(runner.run_task(task_id))
        return store.get_task(task_id)

    @app.get("/api/tasks")
    async def list_tasks(user: dict = Depends(require_user)):
        return store.list_tasks(user_id=user["id"])

    @app.get("/api/tasks/{task_id}")
    async def get_task(task_id: str, user: dict = Depends(require_user)):
        return _get_owned_task(task_id, user)

    @app.get("/api/tasks/{task_id}/events")
    async def task_events(task_id: str, user: dict = Depends(require_user)):
        _get_owned_task(task_id, user)
        return StreamingResponse(
            runner.subscribe(task_id), media_type="text/event-stream"
        )

    @app.post("/api/tasks/{task_id}/resummarize")
    async def resummarize(
        task_id: str,
        req: ResummarizeRequest | None = Body(default=None),
        user: dict = Depends(require_user),
    ):
        _get_owned_task(task_id, user)
        used_quota = _consume_quota_if_needed(user)
        style = req.style if (req and req.style in VALID_STYLES) else "standard"
        try:
            return await runner.resummarize_task(
                task_id, style=style, allow_server_fallback=bool(used_quota)
            )
        except Exception as exc:
            if used_quota:
                store.refund_free_quota(user["id"])
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/tasks/{task_id}/export")
    async def export_task(task_id: str, user: dict = Depends(require_user)):
        task = _get_owned_task(task_id, user)
        if not task.get("markdown"):
            raise HTTPException(status_code=400, detail="无可导出的 Markdown 内容")
        if not cfg.export_dir:
            raise HTTPException(status_code=400, detail="未在 .env 中配置 EXPORT_DIR")
        path = export_markdown_to_dir(
            Path(cfg.export_dir), task["title"] or task["id"], task["markdown"]
        )
        return {"exported_path": str(path)}

    @app.post("/api/video/resolve", status_code=201)
    async def resolve_video(req: VideoResolveRequest, user: dict = Depends(require_user)):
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
            user_id=user["id"],
        )
        store.update_task(task_id, video_quality=quality)
        return store.get_task(task_id)

    @app.post("/api/tasks/{task_id}/video/prepare")
    async def prepare_video(
        task_id: str,
        req: VideoPrepareRequest | None = Body(default=None),
        user: dict = Depends(require_user),
    ):
        task = _get_owned_task(task_id, user)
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

    @app.get("/api/tasks/{task_id}/video/stream")
    async def stream_video(
        task_id: str,
        quality: str | None = Query(default=None),
        user: dict = Depends(require_user),
    ):
        task = _get_owned_task(task_id, user)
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

    @app.get("/api/tasks/{task_id}/video/download")
    async def download_video(
        task_id: str,
        quality: str | None = Query(default=None),
        user: dict = Depends(require_user),
    ):
        task = _get_owned_task(task_id, user)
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

    @app.post("/api/tasks/{task_id}/transcribe")
    async def transcribe_existing_task(
        task_id: str,
        req: TranscribeRequest | None = Body(default=None),
        user: dict = Depends(require_user),
    ):
        task = _get_owned_task(task_id, user)
        used_quota = _consume_quota_if_needed(user)
        style = (
            req.style if (req and req.style in VALID_STYLES) else (task.get("style") or "standard")
        )
        store.update_task(
            task_id,
            style=style,
            status="pending",
            stage_message="等待处理",
            error_message="",
            used_server_quota=used_quota,
        )
        if start_background_tasks:
            asyncio.create_task(runner.run_task(task_id))
        return store.get_task(task_id)

    @app.delete("/api/tasks/{task_id}")
    async def delete_task(task_id: str, user: dict = Depends(require_user)):
        _get_owned_task(task_id, user)
        if not store.delete_task(task_id):
            raise HTTPException(status_code=404, detail="任务不存在")
        delete_task_videos(cfg.video_dir, task_id)
        return {"deleted": True}

    if WEB_DIR.is_dir():
        app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")

        @app.get("/")
        async def index():
            return FileResponse(
                WEB_DIR / "index.html",
                headers={"Cache-Control": "no-store, must-revalidate"},
            )

        @app.get("/favicon.ico")
        async def favicon():
            return FileResponse(
                WEB_DIR / "favicon.svg",
                media_type="image/svg+xml",
                headers={"Cache-Control": "public, max-age=86400"},
            )

        @app.get("/robots.txt")
        async def robots_txt():
            content = (
                "User-agent: *\n"
                "Allow: /\n"
                "Disallow: /api/\n"
                "Sitemap: https://md.cc0001.com/sitemap.xml\n"
            )
            return Response(
                content=content,
                media_type="text/plain; charset=utf-8",
                headers={"Cache-Control": "public, max-age=3600"},
            )

        @app.get("/sitemap.xml")
        async def sitemap_xml():
            xml = (
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                "  <url>\n"
                "    <loc>https://md.cc0001.com/</loc>\n"
                "    <changefreq>weekly</changefreq>\n"
                "    <priority>1.0</priority>\n"
                "  </url>\n"
                "</urlset>\n"
            )
            return Response(
                content=xml,
                media_type="application/xml; charset=utf-8",
                headers={"Cache-Control": "public, max-age=3600"},
            )

    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn

    s = get_settings()
    uvicorn.run("app.main:app", host=s.host, port=s.port, reload=True)
