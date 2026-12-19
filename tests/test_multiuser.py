import hashlib
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from app.auth.security import (
    CaptchaStore,
    SecretBox,
    hash_password,
    mask_api_key,
    validate_password_strength,
    validate_public_base_url,
    verify_password,
)
from app.config import Settings
from app.main import create_app
from app.pipeline.runner import resolve_effective_settings
from app.storage.db import TaskStore


def _issue_captcha(app) -> tuple[str, str]:
    cid, code, svg = app.state.captcha_store.create()
    assert "<svg" in svg
    return cid, code


def test_password_hash_and_verify():
    hashed = hash_password("my-strong-pw")
    assert hashed.startswith("scrypt$")
    assert verify_password("my-strong-pw", hashed) is True
    assert verify_password("wrong-pw", hashed) is False
    assert verify_password("", hashed) is False


def test_password_strength_rules():
    validate_password_strength("Abcdef12")
    validate_password_strength("StrongPass!")
    for weak in ("shortA1", "alllowercase1", "ALLUPPERCASE1", "12345678"):
        with pytest.raises(ValueError):
            validate_password_strength(weak)


def test_captcha_store_single_use_and_svg():
    cs = CaptchaStore()
    cid, code, svg = cs.create()
    assert "<svg" in svg and len(code) == 4
    assert cs.verify_and_consume(cid, "WRONG") is False
    # Consumed after wrong attempt
    assert cs.verify_and_consume(cid, code) is False

    cid2, code2, _ = cs.create()
    assert cs.verify_and_consume(cid2, code2.lower()) is True
    assert cs.verify_and_consume(cid2, code2) is False


def test_secret_box_roundtrip_and_tamper():
    box = SecretBox(b"k" * 32)
    token = box.encrypt("sk-1234567890abcdef")
    assert token.startswith("v1:")
    assert "sk-1234567890abcdef" not in token
    assert box.decrypt(token) == "sk-1234567890abcdef"

    tampered = token[:-2] + ("AA" if token[-2:] != "AA" else "BB")
    assert box.decrypt(tampered) == ""
    assert mask_api_key("sk-1234567890abcdef") == "sk-1****cdef"
    assert mask_api_key("short") == "****"


def test_validate_public_base_url_blocks_ssrf():
    assert validate_public_base_url("https://api.deepseek.com/v1/") == "https://api.deepseek.com/v1"
    for bad in (
        "http://127.0.0.1:8000",
        "http://localhost:8080/v1",
        "http://192.168.1.1/v1",
        "http://10.0.0.2/v1",
        "file:///etc/passwd",
    ):
        with pytest.raises(ValueError):
            validate_public_base_url(bad)


def test_multiuser_invite_byok_isolation_and_admin(tmp_path: Path):
    data_dir = tmp_path / "data"
    store = TaskStore(data_dir / "video2md.db")
    legacy_id = store.create_task("legacy", "https://v.douyin.com/legacy/", "douyin")

    settings = Settings(
        _env_file=None,
        data_dir=data_dir,
        temp_dir=tmp_path / "tmp",
        admin_username="admin",
        admin_password="admin-password",
        invite_code="JOIN2026",
        llm_api_key="server-admin-secret",
        secret_key="unit-test-master-secret",
        default_free_quota=0,
    )
    app = create_app(settings=settings, start_background_tasks=False)

    # Admin logs in and owns migrated legacy task
    admin_client = TestClient(app)
    r = admin_client.post(
        "/api/auth/login", json={"username": "admin", "password": "admin-password"}
    )
    assert r.status_code == 200
    assert r.json()["user"]["role"] == "admin"
    assert r.json()["user"]["configured"] is True
    admin_tasks = admin_client.get("/api/tasks").json()
    assert [t["id"] for t in admin_tasks] == [legacy_id]

    # Public captcha endpoint returns SVG
    cap_resp = admin_client.get("/api/auth/captcha")
    assert cap_resp.status_code == 200
    assert "<svg" in cap_resp.json()["svg"]

    alice_client = TestClient(app)
    # Weak password rejected
    cid, code = _issue_captcha(app)
    weak_reg = alice_client.post(
        "/api/auth/register",
        json={
            "username": "alice",
            "password": "lowercaseonly",
            "invite_code": "JOIN2026",
            "captcha_id": cid,
            "captcha_code": code,
        },
    )
    assert weak_reg.status_code == 400

    # Wrong captcha rejected
    cid, _ = _issue_captcha(app)
    bad_cap = alice_client.post(
        "/api/auth/register",
        json={
            "username": "alice",
            "password": "AlicePassword1",
            "invite_code": "JOIN2026",
            "captcha_id": cid,
            "captcha_code": "0000",
        },
    )
    assert bad_cap.status_code == 400

    # Wrong invite code rejected
    cid, code = _issue_captcha(app)
    bad_reg = alice_client.post(
        "/api/auth/register",
        json={
            "username": "alice",
            "password": "AlicePassword1",
            "invite_code": "WRONG",
            "captcha_id": cid,
            "captcha_code": code,
        },
    )
    assert bad_reg.status_code == 403

    # Valid invite code + strong password + valid captcha registers normal user
    cid, code = _issue_captcha(app)
    ok_reg = alice_client.post(
        "/api/auth/register",
        json={
            "username": "alice",
            "password": "AlicePassword1",
            "invite_code": "JOIN2026",
            "captcha_id": cid,
            "captcha_code": code,
        },
    )
    assert ok_reg.status_code == 201
    assert ok_reg.json()["user"]["role"] == "user"
    assert ok_reg.json()["user"]["configured"] is False

    # Alice cannot see admin's legacy task
    assert alice_client.get("/api/tasks").json() == []
    assert alice_client.get(f"/api/tasks/{legacy_id}").status_code == 404
    assert alice_client.delete(f"/api/tasks/{legacy_id}").status_code == 404

    # Strict BYOK: unconfigured Alice cannot transcribe, CAN resolve video-only
    blocked = alice_client.post(
        "/api/tasks", json={"input": "https://v.douyin.com/alice1/"}
    )
    assert blocked.status_code == 400
    vid_only = alice_client.post(
        "/api/video/resolve", json={"input": "https://x.com/alice/status/12345"}
    )
    assert vid_only.status_code == 201
    assert vid_only.json()["status"] == "video_only"

    # Non-admin cannot toggle use_server_default or access admin API
    assert alice_client.get("/api/admin/users").status_code == 403
    put_res = alice_client.put(
        "/api/user/settings",
        json={
            "asr_provider": "gemini",
            "llm_base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
            "llm_model": "gemini-2.5-flash",
            "llm_api_key": "AIzaAliceSecretKey9999",
            "use_server_default": True,
        },
    )
    assert put_res.status_code == 200
    saved = put_res.json()
    assert saved["configured"] is True
    assert saved["use_server_default"] is False
    assert saved["has_llm_api_key"] is True
    assert saved["llm_api_key_masked"] == "AIza****9999"
    assert "AIzaAliceSecretKey9999" not in str(saved)

    # Effective settings strictly uses Alice's own key, never admin's
    alice_user = store.get_user_by_username("alice")
    alice_raw = store.get_user_settings(alice_user["id"])
    box = SecretBox(hashlib.sha256(b"unit-test-master-secret").digest())
    eff = resolve_effective_settings(settings, alice_user, alice_raw, box)
    assert eff.llm_api_key == "AIzaAliceSecretKey9999"
    assert eff.asr_api_key == "AIzaAliceSecretKey9999"

    # Now Alice can create transcription tasks
    tr_task = alice_client.post(
        "/api/tasks", json={"input": "https://v.douyin.com/alice2/"}
    )
    assert tr_task.status_code == 201

    # Admin sees Alice in user list with task_count == 2, cannot disable self
    users = admin_client.get("/api/admin/users").json()
    alice_row = next(u for u in users if u["username"] == "alice")
    admin_row = next(u for u in users if u["username"] == "admin")
    assert alice_row["task_count"] == 2
    assert (
        admin_client.patch(
            f"/api/admin/users/{admin_row['id']}", json={"is_active": False}
        ).status_code
        == 400
    )

    # Disabling Alice immediately invalidates her session
    disable_resp = admin_client.patch(
        f"/api/admin/users/{alice_row['id']}", json={"is_active": False}
    )
    assert disable_resp.status_code == 200
    assert alice_client.get("/api/tasks").status_code == 401


def test_admin_registration_mode_toggle_and_invite_codes(tmp_path: Path):
    settings = Settings(
        _env_file=None,
        data_dir=tmp_path / "data",
        temp_dir=tmp_path / "tmp",
        admin_username="admin",
        admin_password="admin-password",
    )
    app = create_app(settings=settings, start_background_tasks=False)
    admin_client = TestClient(app)
    assert (
        admin_client.post(
            "/api/auth/login", json={"username": "admin", "password": "admin-password"}
        ).status_code
        == 200
    )

    # Default mode is invite
    reg_info = admin_client.get("/api/admin/registration").json()
    assert reg_info["mode"] == "invite"

    # Generate one-time invite code
    gen = admin_client.post("/api/admin/invites")
    assert gen.status_code == 201
    code = gen.json()["code"]
    assert code.startswith("MEI-")

    # Bob registers with generated code -> succeeds
    bob_client = TestClient(app)
    cid, cap = _issue_captcha(app)
    assert (
        bob_client.post(
            "/api/auth/register",
            json={
                "username": "bob",
                "password": "BobPassword1",
                "invite_code": code,
                "captcha_id": cid,
                "captcha_code": cap,
            },
        ).status_code
        == 201
    )
    # Non-admin cannot access registration/invite admin APIs
    assert bob_client.get("/api/admin/registration").status_code == 403
    assert bob_client.post("/api/admin/invites").status_code == 403

    # Reusing single-use code fails
    reuse_client = TestClient(app)
    cid, cap = _issue_captcha(app)
    assert (
        reuse_client.post(
            "/api/auth/register",
            json={
                "username": "eve",
                "password": "EvePassword1",
                "invite_code": code,
                "captcha_id": cid,
                "captcha_code": cap,
            },
        ).status_code
        == 403
    )
    codes = admin_client.get("/api/admin/registration").json()["invite_codes"]
    assert codes[0]["used_by"] == "bob"

    # Toggle to open registration -> Charlie registers without invite code
    assert (
        admin_client.put("/api/admin/registration", json={"mode": "open"}).status_code
        == 200
    )
    health_open = TestClient(app).get("/api/health").json()
    assert health_open["registration_mode"] == "open"
    assert health_open["invite_required"] is False

    charlie_client = TestClient(app)
    cid, cap = _issue_captcha(app)
    assert (
        charlie_client.post(
            "/api/auth/register",
            json={
                "username": "charlie",
                "password": "CharliePassword1",
                "captcha_id": cid,
                "captcha_code": cap,
            },
        ).status_code
        == 201
    )

    # Toggle back to invite mode -> Dave without code is rejected
    assert (
        admin_client.put("/api/admin/registration", json={"mode": "invite"}).status_code
        == 200
    )
    cid, cap = _issue_captcha(app)
    assert (
        TestClient(app)
        .post(
            "/api/auth/register",
            json={
                "username": "dave",
                "password": "DavePassword1",
                "captcha_id": cid,
                "captcha_code": cap,
            },
        )
        .status_code
        == 403
    )

    # Generate and delete an unused invite code
    gen2 = admin_client.post("/api/admin/invites").json()["code"]
    assert admin_client.delete(f"/api/admin/invites/{gen2}").status_code == 200


@pytest.mark.asyncio
async def test_free_trial_quota_and_refund_on_failure(tmp_path: Path):
    from app.pipeline.runner import PipelineRunner

    settings = Settings(
        _env_file=None,
        data_dir=tmp_path / "data",
        temp_dir=tmp_path / "tmp",
        admin_username="admin",
        admin_password="admin-password",
        invite_code="TRIALCODE",
        llm_api_key="server-trial-key",
        default_free_quota=3,
    )
    app = create_app(settings=settings, start_background_tasks=False)
    user_client = TestClient(app)
    cid, cap = _issue_captcha(app)
    reg = user_client.post(
        "/api/auth/register",
        json={
            "username": "trialuser",
            "password": "TrialPassword1",
            "invite_code": "TRIALCODE",
            "captcha_id": cid,
            "captcha_code": cap,
        },
    )
    assert reg.status_code == 201
    assert reg.json()["user"]["free_quota_limit"] == 3
    assert reg.json()["user"]["free_quota_remaining"] == 3
    assert reg.json()["user"]["disclaimer_accepted"] is False

    acc = user_client.post("/api/auth/accept-disclaimer")
    assert acc.status_code == 200
    assert acc.json()["user"]["disclaimer_accepted"] is True
    assert acc.json()["user"]["disclaimer_accepted_at"]
    assert user_client.get("/api/auth/me").json()["disclaimer_accepted"] is True

    # Uses 3 free trial transcriptions without configuring own API key
    created_ids = []
    for i in range(3):
        r = user_client.post(
            "/api/tasks", json={"input": f"https://v.douyin.com/t{i}/"}
        )
        assert r.status_code == 201
        assert r.json()["used_server_quota"] == 1
        created_ids.append(r.json()["id"])

    me = user_client.get("/api/auth/me").json()
    assert me["free_quota_used"] == 3
    assert me["free_quota_remaining"] == 0

    # 4th transcription blocked until user configures own API key
    blocked = user_client.post(
        "/api/tasks", json={"input": "https://v.douyin.com/t4/"}
    )
    assert blocked.status_code == 400
    assert "3 次免费试用额度已用完" in blocked.json()["detail"]

    # Video-only still allowed even after quota exhausted
    assert (
        user_client.post(
            "/api/video/resolve", json={"input": "https://x.com/u/status/999"}
        ).status_code
        == 201
    )

    # Failed trial task refunds 1 quota automatically
    class FailingExtractor:
        async def extract(self, url, platform, work_dir):
            raise RuntimeError("boom")

    store = TaskStore(settings.db_path)
    runner = PipelineRunner(
        settings=settings,
        store=store,
        extractor_factory=lambda platform, s: FailingExtractor(),
    )
    await runner.run_task(created_ids[0])
    me_after_fail = user_client.get("/api/auth/me").json()
    assert me_after_fail["free_quota_used"] == 2
    assert me_after_fail["free_quota_remaining"] == 1

    # Admin sees updated quota stats
    admin_client = TestClient(app)
    admin_client.post(
        "/api/auth/login", json={"username": "admin", "password": "admin-password"}
    )
    users = admin_client.get("/api/admin/users").json()
    trial_row = next(u for u in users if u["username"] == "trialuser")
    assert trial_row["free_quota_used"] == 2
    assert trial_row["free_quota_limit"] == 3
