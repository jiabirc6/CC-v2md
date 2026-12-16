from app.config import Settings
from app.extractor import get_extractor
from app.extractor.douyin_extractor import (
    DouyinExtractor,
    _parse_router_data,
    extract_aweme_id_from_url,
)
from app.extractor.ytdlp_extractor import YtDlpExtractor


def test_extract_aweme_id_from_url():
    assert extract_aweme_id_from_url("https://www.douyin.com/video/7441234567890123456") == "7441234567890123456"
    assert extract_aweme_id_from_url("https://www.iesdouyin.com/share/video/7441234567890123456/?region=CN") == "7441234567890123456"
    assert extract_aweme_id_from_url("https://www.douyin.com/note/7441234567890123456") == "7441234567890123456"
    assert extract_aweme_id_from_url("https://v.douyin.com/iRNBfab/") is None
    assert extract_aweme_id_from_url("https://www.douyin.com/") is None


def test_parse_router_data_valid_with_trailing_semicolon():
    html = (
        '<script>window._ROUTER_DATA = {"loaderData": {"video_(id)/page": '
        '{"videoInfoRes": {"item_list": [{"desc": "test", "aweme_id": "123"}]}}}}; </script>'
    )
    item = _parse_router_data(html)
    assert item == {"desc": "test", "aweme_id": "123"}


def test_parse_router_data_handles_invalid_and_null_fields():
    assert _parse_router_data("<html>no router data</html>") is None
    assert _parse_router_data("<script>window._ROUTER_DATA = {bad json}</script>") is None
    assert _parse_router_data('<script>window._ROUTER_DATA = {"loaderData": null}</script>') is None
    assert (
        _parse_router_data(
            '<script>window._ROUTER_DATA = {"loaderData": {"page": {"videoInfoRes": null}}}</script>'
        )
        is None
    )
    assert (
        _parse_router_data(
            '<script>window._ROUTER_DATA = {"loaderData": {"page": {"videoInfoRes": {"item_list": null}}}}</script>'
        )
        is None
    )


def test_get_extractor_routes_by_platform():
    settings = Settings(_env_file=None)
    assert isinstance(get_extractor("douyin", settings), DouyinExtractor)
    assert isinstance(get_extractor("youtube", settings), YtDlpExtractor)
    assert isinstance(get_extractor("x", settings), YtDlpExtractor)
