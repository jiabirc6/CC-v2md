from app.extractor.base import MediaInfo
from app.summarizer.markdown_builder import build_markdown, sanitize_filename


def test_sanitize_filename():
    assert sanitize_filename('AI: 如何高效/学习? <2026>') == "AI_ 如何高效_学习_ _2026_"


def test_build_markdown_with_summary():
    media = MediaInfo(
        title="高效提示词指南",
        author="测试博主",
        platform="youtube",
        url="https://youtu.be/abc",
        duration=125,
    )
    md = build_markdown(media=media, transcript="第一句。\n第二句。", summary="## 核心摘要\n- 要点1")
    assert "---" in md
    assert 'title: "高效提示词指南"' in md
    assert "platform: youtube" in md
    assert "duration: 02:05" in md
    assert "## 核心摘要" in md
    assert "## 完整逐字稿" in md
    assert "第一句。" in md


def test_build_markdown_fallback_without_summary():
    media = MediaInfo(
        title="口播视频",
        author="作者A",
        platform="douyin",
        url="https://www.douyin.com/video/123",
    )
    md = build_markdown(media=media, transcript="原始逐字稿文本", summary=None)
    assert "AI 整理未完成" in md
    assert "原始逐字稿文本" in md
