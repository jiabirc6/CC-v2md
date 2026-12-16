from pathlib import Path
from unittest.mock import MagicMock
import pytest
import yt_dlp

from app.config import Settings
from app.extractor.base import clean_subtitle_text
from app.extractor.ytdlp_extractor import YtDlpExtractor, _find_media_file, build_ytdlp_opts


def test_clean_vtt_subtitle_removes_headers_and_duplicates():
    vtt = """WEBVTT
Kind: captions
Language: zh-Hans

00:00:01.000 --> 00:00:03.000
大家好，欢迎来到今天的分享

00:00:03.000 --> 00:00:05.000
大家好，欢迎来到今天的分享

00:00:05.000 --> 00:00:08.000
<c>今天我们聊一聊</c> AI 工具开发
"""
    cleaned = clean_subtitle_text(vtt)
    assert cleaned == "大家好，欢迎来到今天的分享\n今天我们聊一聊 AI 工具开发"


def test_clean_vtt_subtitle_preserves_notebook_and_removes_note_comments():
    vtt = """WEBVTT
NOTE This is a VTT comment
NOTE

00:00:01.000 --> 00:00:03.000
NOTEBOOK is a useful tool
"""
    cleaned = clean_subtitle_text(vtt)
    assert cleaned == "NOTEBOOK is a useful tool"


def test_build_ytdlp_opts_uses_proxy_for_youtube(tmp_path: Path):
    opts = build_ytdlp_opts(
        output_dir=tmp_path,
        proxy="http://127.0.0.1:7890",
        cookies_file="",
        use_proxy=True,
    )
    assert opts["proxy"] == "http://127.0.0.1:7890"
    assert opts["writesubtitles"] is True
    assert opts["writeautomaticsub"] is True


def test_build_ytdlp_opts_omits_proxy_when_disabled(tmp_path: Path):
    opts = build_ytdlp_opts(
        output_dir=tmp_path,
        proxy="http://127.0.0.1:7890",
        cookies_file="",
        use_proxy=False,
    )
    assert "proxy" not in opts


def test_find_media_file_ignores_ass_ttml_lrc(tmp_path: Path):
    (tmp_path / "sub.ass").write_text("ass", encoding="utf-8")
    (tmp_path / "sub.ttml").write_text("ttml", encoding="utf-8")
    (tmp_path / "sub.lrc").write_text("lrc", encoding="utf-8")
    assert _find_media_file(tmp_path) is None


def test_ytdlp_extractor_raises_when_info_is_none(tmp_path: Path, monkeypatch):
    mock_ydl = MagicMock()
    mock_ydl.extract_info.return_value = None
    mock_cm = MagicMock()
    mock_cm.__enter__.return_value = mock_ydl
    mock_cm.__exit__.return_value = False
    monkeypatch.setattr("app.extractor.ytdlp_extractor.yt_dlp.YoutubeDL", lambda opts: mock_cm)

    extractor = YtDlpExtractor(Settings())
    with pytest.raises(RuntimeError, match="未能获取到视频元信息"):
        extractor._run_sync("https://example.com/video", "youtube", tmp_path)


def test_ytdlp_extractor_wraps_download_error(tmp_path: Path, monkeypatch):
    mock_ydl = MagicMock()
    mock_ydl.extract_info.side_effect = yt_dlp.utils.DownloadError("network timeout")
    mock_cm = MagicMock()
    mock_cm.__enter__.return_value = mock_ydl
    mock_cm.__exit__.return_value = False
    monkeypatch.setattr("app.extractor.ytdlp_extractor.yt_dlp.YoutubeDL", lambda opts: mock_cm)

    extractor = YtDlpExtractor(Settings())
    with pytest.raises(RuntimeError, match="yt-dlp 解析/下载失败"):
        extractor._run_sync("https://example.com/video", "youtube", tmp_path)


@pytest.mark.asyncio
async def test_ytdlp_extractor_youtube_falls_back_to_gemini(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    import httpx

    def handler(request: httpx.Request) -> httpx.Response:
        if "oembed" in str(request.url):
            return httpx.Response(200, json={"title": "YT标题", "author_name": "YT作者"})
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {"content": {"parts": [{"text": "这是 Gemini 直接提取的逐字稿。"}]}}
                ]
            },
        )

    settings = Settings(
        _env_file=None,
        llm_base_url="https://generativelanguage.googleapis.com/v1beta/openai",
        llm_api_key="gemini-key",
        llm_model="gemini-3.5-flash-lite",
    )
    extractor = YtDlpExtractor(settings, transport=httpx.MockTransport(handler))
    monkeypatch.setattr(
        extractor,
        "_run_sync",
        lambda *a, **kw: (_ for _ in ()).throw(RuntimeError("Sign in to confirm you're not a bot")),
    )

    media = await extractor.extract("https://youtu.be/abc", "youtube", tmp_path)
    assert media.title == "YT标题"
    assert media.author == "YT作者"
    assert media.subtitles_text == "这是 Gemini 直接提取的逐字稿。"


