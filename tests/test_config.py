from pathlib import Path
from app.config import Settings


def test_settings_defaults(tmp_path: Path):
    settings = Settings(
        _env_file=None,
        data_dir=tmp_path / "data",
        temp_dir=tmp_path / "tmp",
    )
    assert settings.host == "127.0.0.1"
    assert settings.port == 8000
    assert settings.asr_provider == "api"
    assert settings.max_audio_mb == 24
    assert settings.db_path == tmp_path / "data" / "video2md.db"
