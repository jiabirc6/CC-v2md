import os
from pathlib import Path
import time
from fastapi.testclient import TestClient

from app.config import Settings
from app.extractor.video_fetcher import (
    VideoFetcher,
    VideoResult,
    _pick_douyin_stream_url,
    build_video_cache_path,
    build_video_ytdlp_opts,
    normalize_quality,
    prune_video_cache,
)
from app.main import create_app


class FakeVideoFetcher(VideoFetcher):
    def __init__(self, settings: Settings, payload: bytes = b"0123456789abcdef") -> None:
        super().__init__(settings)
        self.payload = payload
        self.calls: list[tuple[str, str, str]] = []

    async def fetch_video(
        self,
        task_id: str,
        url: str,
        platform: str,
        quality: str | None = None,
        fallback_title: str = "",
        fallback_author: str = "",
        fallback_duration: int | None = None,
    ) -> VideoResult:
        q = normalize_quality(quality, self.settings.default_video_quality)
        self.calls.append((task_id, platform, q))
        path = build_video_cache_path(self.settings.video_dir, task_id, q)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(self.payload)
        return VideoResult(
            path=path,
            title=fallback_title or "测试视频标题",
            author=fallback_author or "测试作者",
            url=url,
            platform=platform,
            quality=q,
            duration=fallback_duration or 42,
            size_bytes=len(self.payload),
        )


def test_normalize_quality_and_ytdlp_opts(tmp_path: Path):
    assert normalize_quality("1080P") == "1080p"
    assert normalize_quality("invalid", default="720p") == "720p"

    opts_720 = build_video_ytdlp_opts(
        output_dir=tmp_path,
        quality="720p",
        proxy="http://127.0.0.1:7890",
        cookies_file="",
        use_proxy=True,
    )
    assert "height<=720" in opts_720["format"]
    assert opts_720["merge_output_format"] == "mp4"
    assert opts_720["proxy"] == "http://127.0.0.1:7890"

    opts_1080 = build_video_ytdlp_opts(
        output_dir=tmp_path,
        quality="1080p",
        proxy=None,
        cookies_file="",
        use_proxy=False,
    )
    assert "height<=1080" in opts_1080["format"]
    assert "proxy" not in opts_1080


def test_pick_douyin_stream_url_prefers_quality_and_strips_watermark():
    item = {
        "video": {
            "bit_rate": [
                {"play_addr": {"height": 1080, "url_list": ["https://cdn/playwm/1080.mp4"]}},
                {"play_addr": {"height": 720, "url_list": ["https://cdn/playwm/720.mp4"]}},
            ]
        }
    }
    assert _pick_douyin_stream_url(item, "720p") == "https://cdn/play/720.mp4"
    assert _pick_douyin_stream_url(item, "1080p") == "https://cdn/play/1080.mp4"


def test_prune_video_cache_removes_oldest_and_keeps_active(tmp_path: Path):
    video_dir = tmp_path / "videos"
    video_dir.mkdir()
    old_file = video_dir / "a_720p.mp4"
    mid_file = video_dir / "b_720p.mp4"
    new_file = video_dir / "c_720p.mp4"

    chunk = b"x" * (600 * 1024)  # ~0.6MB each, total ~1.8MB > 1MB limit
    for idx, f in enumerate([old_file, mid_file, new_file], start=1):
        f.write_bytes(chunk)
        os.utime(f, (idx * 1000, idx * 1000))

    removed = prune_video_cache(video_dir, max_mb=1, keep={new_file})
    assert old_file in removed
    assert mid_file in removed
    assert not old_file.exists()
    assert not mid_file.exists()
    assert new_file.exists()


def test_prune_video_cache_removes_expired_files_by_ttl(tmp_path: Path):
    video_dir = tmp_path / "videos"
    video_dir.mkdir()
    expired_file = video_dir / "old_720p.mp4"
    fresh_file = video_dir / "fresh_720p.mp4"

    expired_file.write_bytes(b"old")
    fresh_file.write_bytes(b"new")

    now = time.time()
    os.utime(expired_file, (now - 16 * 86400, now - 16 * 86400))
    os.utime(fresh_file, (now - 2 * 86400, now - 2 * 86400))

    removed = prune_video_cache(video_dir, max_mb=2048, max_age_days=15)
    assert expired_file in removed
    assert not expired_file.exists()
    assert fresh_file.exists()


def test_video_resolve_prepare_stream_download_and_delete(tmp_path: Path):
    settings = Settings(
        _env_file=None,
        data_dir=tmp_path / "data",
        temp_dir=tmp_path / "tmp",
        admin_username="admin",
        admin_password="secret-password",
        llm_api_key="server-test-key",
    )
    fake_fetcher = FakeVideoFetcher(settings)
    app = create_app(
        settings=settings,
        start_background_tasks=False,
        video_fetcher=fake_fetcher,
    )
    client = TestClient(app)
    assert (
        client.post(
            "/api/auth/login", json={"username": "admin", "password": "secret-password"}
        ).status_code
        == 200
    )

    health = client.get("/api/health").json()
    assert health["video_platforms"] == ["douyin", "x"]
    assert health["default_video_quality"] == "720p"
    assert health["video_cache_max_mb"] == 2048
    assert health["video_cache_ttl_days"] == 15

    # Reject unsupported platforms (YouTube / Bilibili)
    bad_yt = client.post("/api/video/resolve", json={"input": "https://youtu.be/abc"})
    assert bad_yt.status_code == 400
    bad_bili = client.post(
        "/api/video/resolve", json={"input": "https://www.bilibili.com/video/BV1xx"}
    )
    assert bad_bili.status_code == 400

    # Resolve X video in video_only mode
    resolved = client.post(
        "/api/video/resolve",
        json={"input": "https://x.com/demo/status/123456", "quality": "1080p"},
    )
    assert resolved.status_code == 201
    task = resolved.json()
    task_id = task["id"]
    assert task["platform"] == "x"
    assert task["status"] == "video_only"
    assert task["video_quality"] == "1080p"

    # Stream before prepare -> 404
    assert client.get(f"/api/tasks/{task_id}/video/stream?quality=1080p").status_code == 404

    # Prepare video on demand
    prep = client.post(
        f"/api/tasks/{task_id}/video/prepare", json={"quality": "1080p"}
    )
    assert prep.status_code == 200
    prep_data = prep.json()
    assert prep_data["ready"] is True
    assert prep_data["quality"] == "1080p"
    assert prep_data["task"]["title"] == "测试视频标题"

    # Stream with Range header (206 Partial Content)
    stream_resp = client.get(
        prep_data["stream_url"], headers={"Range": "bytes=0-3"}
    )
    assert stream_resp.status_code == 206
    assert stream_resp.content == b"0123"

    # Download with attachment header
    dl_resp = client.get(prep_data["download_url"])
    assert dl_resp.status_code == 200
    assert "attachment;" in dl_resp.headers["content-disposition"]
    assert dl_resp.content == fake_fetcher.payload

    # Upgrade video_only task to transcription
    tr_resp = client.post(
        f"/api/tasks/{task_id}/transcribe", json={"style": "ai_feed"}
    )
    assert tr_resp.status_code == 200
    assert tr_resp.json()["status"] == "pending"
    assert tr_resp.json()["style"] == "ai_feed"

    # Delete task removes cached video file
    cached_file = build_video_cache_path(settings.video_dir, task_id, "1080p")
    assert cached_file.exists()
    del_resp = client.delete(f"/api/tasks/{task_id}")
    assert del_resp.status_code == 200
    assert not cached_file.exists()
