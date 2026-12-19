from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    host: str = "127.0.0.1"
    port: int = 8000
    data_dir: Path = Path("data")
    temp_dir: Path = Path("data/tmp")

    http_proxy: str = ""
    https_proxy: str = ""
    cookies_file: str = ""

    asr_provider: str = "api"
    asr_base_url: str = "https://api.siliconflow.cn/v1"
    asr_api_key: str = ""
    asr_model: str = "FunAudioLLM/SenseVoiceSmall"
    asr_use_proxy: bool = False
    local_whisper_model: str = "small"
    max_audio_mb: int = 24

    llm_base_url: str = "https://api.deepseek.com/v1"
    llm_api_key: str = ""
    llm_model: str = "deepseek-chat"
    llm_use_proxy: bool = False

    export_dir: str = ""
    auto_export: bool = False
    access_password: str = ""
    invite_code: str = ""
    admin_username: str = "admin"
    admin_password: str = ""
    secret_key: str = ""
    session_ttl_days: int = 30
    default_free_quota: int = 3
    video_cache_max_mb: int = 2048
    video_cache_ttl_days: int = 15
    default_video_quality: str = "720p"

    @property
    def db_path(self) -> Path:
        return self.data_dir / "video2md.db"

    @property
    def video_dir(self) -> Path:
        return self.data_dir / "videos"

    @property
    def proxy_url(self) -> str | None:
        return self.https_proxy or self.http_proxy or None

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        self.video_dir.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_dirs()
    return settings
