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


@pytest.mark.asyncio
async def test_asr_client_empty_chunks():
    settings = Settings(_env_file=None, asr_api_key="test-key")
    client = ASRClient(settings)
    with pytest.raises(ValueError, match="音频切片列表为空"):
        await client.transcribe_chunks([])


@pytest.mark.asyncio
async def test_asr_client_missing_api_key(tmp_path: Path):
    chunk = tmp_path / "c1.mp3"
    chunk.write_bytes(b"fake1")
    settings = Settings(_env_file=None, asr_api_key="")
    client = ASRClient(settings)
    with pytest.raises(RuntimeError, match="ASR_API_KEY"):
        await client.transcribe_chunks([chunk])


@pytest.mark.asyncio
async def test_asr_client_http_500_error(tmp_path: Path):
    chunk = tmp_path / "c1.mp3"
    chunk.write_bytes(b"fake1")

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="internal server error")

    settings = Settings(
        _env_file=None,
        asr_api_key="test-key",
        asr_base_url="https://api.example.com/v1",
    )
    client = ASRClient(settings, transport=httpx.MockTransport(handler))
    with pytest.raises(RuntimeError, match=r"ASR 接口报错 \(500\)"):
        await client.transcribe_chunks([chunk])


@pytest.mark.asyncio
async def test_asr_client_invalid_provider(tmp_path: Path):
    chunk = tmp_path / "c1.mp3"
    chunk.write_bytes(b"fake1")
    settings = Settings(_env_file=None, asr_api_key="test-key", asr_provider="unknown")
    client = ASRClient(settings)
    with pytest.raises(ValueError, match="不支持的 ASR_PROVIDER"):
        await client.transcribe_chunks([chunk])


@pytest.mark.asyncio
async def test_asr_client_http_error(tmp_path: Path):
    chunk = tmp_path / "c1.mp3"
    chunk.write_bytes(b"fake1")

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection failed", request=request)

    settings = Settings(
        _env_file=None,
        asr_api_key="test-key",
        asr_base_url="https://api.example.com/v1",
    )
    client = ASRClient(settings, transport=httpx.MockTransport(handler))
    with pytest.raises(RuntimeError, match="ASR 请求失败"):
        await client.transcribe_chunks([chunk])


@pytest.mark.asyncio
async def test_asr_client_invalid_json_payload(tmp_path: Path):
    chunk = tmp_path / "c1.mp3"
    chunk.write_bytes(b"fake1")

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="not-json")

    settings = Settings(
        _env_file=None,
        asr_api_key="test-key",
        asr_base_url="https://api.example.com/v1",
    )
    client = ASRClient(settings, transport=httpx.MockTransport(handler))
    with pytest.raises(RuntimeError, match="ASR 返回格式异常"):
        await client.transcribe_chunks([chunk])


@pytest.mark.asyncio
async def test_asr_client_gemini_audio(tmp_path: Path):
    chunk = tmp_path / "c1.mp3"
    chunk.write_bytes(b"fake-mp3")

    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "这是 Gemini 转录的逐字稿"}}]},
        )

    settings = Settings(
        _env_file=None,
        asr_provider="gemini",
        llm_base_url="https://generativelanguage.googleapis.com/v1beta/openai",
        llm_api_key="gemini-key",
        llm_model="gemini-3.5-flash-lite",
        llm_use_proxy=False,
    )
    client = ASRClient(settings, transport=httpx.MockTransport(handler))
    result = await client.transcribe_chunks([chunk])
    assert result == "这是 Gemini 转录的逐字稿"


@pytest.mark.asyncio
async def test_asr_client_gemini_retries_on_503(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    chunk = tmp_path / "c1.mp3"
    chunk.write_bytes(b"fake-mp3")
    attempts = 0

    async def no_sleep(_: float) -> None:
        return None

    monkeypatch.setattr("app.transcriber.asr_client.asyncio.sleep", no_sleep)

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts < 2:
            return httpx.Response(503, text="high demand")
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "重试后成功"}}]},
        )

    settings = Settings(
        _env_file=None,
        asr_provider="gemini",
        llm_base_url="https://generativelanguage.googleapis.com/v1beta/openai",
        llm_api_key="gemini-key",
        llm_model="gemini-3.5-flash-lite",
        llm_use_proxy=False,
    )
    client = ASRClient(settings, transport=httpx.MockTransport(handler))
    result = await client.transcribe_chunks([chunk])
    assert result == "重试后成功"
    assert attempts == 2

