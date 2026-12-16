from app.config import Settings
from app.extractor import get_extractor
from app.extractor.douyin_extractor import DouyinExtractor, extract_aweme_id_from_url
from app.extractor.ytdlp_extractor import YtDlpExtractor


def test_extract_aweme_id_from_url():
    assert extract_aweme_id_from_url("https://www.douyin.com/video/7441234567890123456") == "7441234567890123456"
    assert extract_aweme_id_from_url("https://www.iesdouyin.com/share/video/7441234567890123456/?region=CN") == "7441234567890123456"
    assert extract_aweme_id_from_url("https://www.douyin.com/note/7441234567890123456") == "7441234567890123456"


def test_get_extractor_routes_by_platform():
    settings = Settings(_env_file=None)
    assert isinstance(get_extractor("douyin", settings), DouyinExtractor)
    assert isinstance(get_extractor("youtube", settings), YtDlpExtractor)
    assert isinstance(get_extractor("x", settings), YtDlpExtractor)
