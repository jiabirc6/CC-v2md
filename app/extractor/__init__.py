from app.config import Settings
from app.extractor.base import BaseExtractor
from app.extractor.douyin_extractor import DouyinExtractor
from app.extractor.ytdlp_extractor import YtDlpExtractor


def get_extractor(platform: str, settings: Settings) -> BaseExtractor:
    if platform == "douyin":
        return DouyinExtractor(settings)
    return YtDlpExtractor(settings)
