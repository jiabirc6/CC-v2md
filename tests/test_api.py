from pathlib import Path
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def test_create_task_rejects_invalid_input(tmp_path: Path):
    settings = Settings(_env_file=None, data_dir=tmp_path / "data", temp_dir=tmp_path / "tmp")
    app = create_app(settings=settings, start_background_tasks=False)
    client = TestClient(app)

    resp = client.post("/api/tasks", json={"input": "没有链接的文本"})
    assert resp.status_code == 400


def test_create_and_list_task(tmp_path: Path):
    settings = Settings(_env_file=None, data_dir=tmp_path / "data", temp_dir=tmp_path / "tmp")
    app = create_app(settings=settings, start_background_tasks=False)
    client = TestClient(app)

    resp = client.post("/api/tasks", json={"input": "分享视频 https://v.douyin.com/abc/"})
    assert resp.status_code == 201
    data = resp.json()
    assert data["platform"] == "douyin"
    task_id = data["id"]

    list_resp = client.get("/api/tasks")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1
    assert list_resp.json()[0]["id"] == task_id


def test_access_password_protects_tasks_and_unlocks(tmp_path: Path):
    settings = Settings(
        _env_file=None,
        data_dir=tmp_path / "data",
        temp_dir=tmp_path / "tmp",
        access_password="secret-pass",
    )
    app = create_app(settings=settings, start_background_tasks=False)
    client = TestClient(app)

    assert client.get("/api/tasks").status_code == 401
    assert client.post("/api/auth", json={"password": "wrong"}).status_code == 401

    ok_resp = client.post("/api/auth", json={"password": "secret-pass"})
    assert ok_resp.status_code == 200
    assert client.get("/api/tasks").status_code == 200


def test_create_task_accepts_style(tmp_path: Path):
    settings = Settings(_env_file=None, data_dir=tmp_path / "data", temp_dir=tmp_path / "tmp")
    app = create_app(settings=settings, start_background_tasks=False)
    client = TestClient(app)

    resp = client.post(
        "/api/tasks",
        json={"input": "https://youtu.be/abc", "style": "ai_feed"},
    )
    assert resp.status_code == 201
    assert resp.json()["style"] == "ai_feed"
