from pathlib import Path
from app.extractor.base import clean_subtitle_text
from app.extractor.ytdlp_extractor import build_ytdlp_opts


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
