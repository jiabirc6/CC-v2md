from pathlib import Path
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def _make_configured_client(tmp_path: Path) -> TestClient:
    settings = Settings(
        _env_file=None,
        data_dir=tmp_path / "data",
        temp_dir=tmp_path / "tmp",
        admin_username="admin",
        admin_password="secret-password",
        llm_api_key="server-test-key",
        invite_code="INVITE123",
    )
    app = create_app(settings=settings, start_background_tasks=False)
    client = TestClient(app)
    resp = client.post(
        "/api/auth/login",
        json={"username": "admin", "password": "secret-password"},
    )
    assert resp.status_code == 200
    return client


def test_create_task_rejects_invalid_input(tmp_path: Path):
    client = _make_configured_client(tmp_path)
    resp = client.post("/api/tasks", json={"input": "没有链接的文本"})
    assert resp.status_code == 400


def test_create_and_list_task(tmp_path: Path):
    client = _make_configured_client(tmp_path)
    resp = client.post("/api/tasks", json={"input": "分享视频 https://v.douyin.com/abc/"})
    assert resp.status_code == 201
    data = resp.json()
    assert data["platform"] == "douyin"
    task_id = data["id"]

    list_resp = client.get("/api/tasks")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1
    assert list_resp.json()[0]["id"] == task_id


def test_auth_protects_tasks_and_unlocks(tmp_path: Path):
    settings = Settings(
        _env_file=None,
        data_dir=tmp_path / "data",
        temp_dir=tmp_path / "tmp",
        admin_username="admin",
        admin_password="secret-password",
    )
    app = create_app(settings=settings, start_background_tasks=False)
    client = TestClient(app)

    assert client.get("/api/tasks").status_code == 401
    assert (
        client.post(
            "/api/auth/login", json={"username": "admin", "password": "wrong"}
        ).status_code
        == 401
    )

    ok_resp = client.post(
        "/api/auth/login", json={"username": "admin", "password": "secret-password"}
    )
    assert ok_resp.status_code == 200
    assert client.get("/api/tasks").status_code == 200


def test_create_task_accepts_style(tmp_path: Path):
    client = _make_configured_client(tmp_path)
    resp = client.post(
        "/api/tasks",
        json={"input": "https://youtu.be/abc", "style": "ai_feed"},
    )
    assert resp.status_code == 201
    assert resp.json()["style"] == "ai_feed"


def test_seo_robots_and_sitemap(tmp_path: Path):
    settings = Settings(
        _env_file=None,
        data_dir=tmp_path / "data",
        temp_dir=tmp_path / "tmp",
        admin_username="admin",
        admin_password="secret-password",
    )
    app = create_app(settings=settings, start_background_tasks=False)
    client = TestClient(app)

    robots = client.get("/robots.txt")
    assert robots.status_code == 200
    assert "text/plain" in robots.headers["content-type"]
    assert "Sitemap: https://md.cc0001.com/sitemap.xml" in robots.text

    sitemap = client.get("/sitemap.xml")
    assert sitemap.status_code == 200
    assert "application/xml" in sitemap.headers["content-type"]
    assert "<loc>https://md.cc0001.com/</loc>" in sitemap.text
