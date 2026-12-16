from pathlib import Path
import pytest
import httpx

from app.config import Settings
from app.transcriber.asr_client import ASRClient


@pytest.mark.asyncio
async def test_asr_client_transcribe_chunks(tmp_path: Path):
    chunk1 = tmp_path / "c1.mp3"
    chunk2 = tmp_path / "c2.mp3"
    chunk1.write_bytes(b"fake1")
    chunk2.write_bytes(b"fake2")

    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        idx = len(calls)
        return httpx.Response(200, json={"text": f"第{idx}段内容"})

    transport = httpx.MockTransport(handler)
    settings = Settings(
        _env_file=None,
        asr_api_key="test-key",
        asr_base_url="https://api.example.com/v1",
        asr_model="SenseVoiceSmall",
    )
    client = ASRClient(settings, transport=transport)
    result = await client.transcribe_chunks([chunk1, chunk2])
    assert result == "第1段内容\n第2段内容"
    assert len(calls) == 2
