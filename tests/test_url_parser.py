import pytest
from app.extractor.url_parser import parse_video_input, ParsedLink


def test_parse_douyin_share_text():
    raw = "7.43 复制打开抖音，看看【某某的作品】真棒 https://v.douyin.com/iRNB5abc/ 01/23"
    parsed = parse_video_input(raw)
    assert parsed == ParsedLink(
        url="https://v.douyin.com/iRNB5abc/",
        platform="douyin",
    )


def test_parse_youtube_short_url():
    parsed = parse_video_input("Watch this: https://youtu.be/dQw4w9WgXcQ?si=123")
    assert parsed.platform == "youtube"
    assert parsed.url == "https://youtu.be/dQw4w9WgXcQ?si=123"


def test_parse_x_url():
    parsed = parse_video_input("https://x.com/elonmusk/status/1234567890")
    assert parsed.platform == "x"
    assert parsed.url == "https://x.com/elonmusk/status/1234567890"


def test_parse_twitter_url():
    parsed = parse_video_input("https://twitter.com/user/status/999")
    assert parsed.platform == "x"


def test_parse_bilibili_url():
    parsed = parse_video_input("https://www.bilibili.com/video/BV1xx411c7mD")
    assert parsed.platform == "bilibili"


def test_parse_invalid_input_raises():
    with pytest.raises(ValueError, match="未识别到有效的视频链接"):
        parse_video_input("这里没有任何网址，只是一段纯文字")


def test_parse_generic_domains_not_misclassified():
    assert parse_video_input("https://www.reddit.com/r/python/123").platform == "generic"
    assert parse_video_input("https://www.netflix.com/watch/1").platform == "generic"
