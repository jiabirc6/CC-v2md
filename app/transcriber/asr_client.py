import asyncio
import base64
from pathlib import Path
import httpx

from app.config import Settings


class ASRClient:
    def __init__(
        self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None
    ) -> None:
        self.settings = settings
        self.transport = transport

    async def transcribe_chunks(self, chunks: list[Path]) -> str:
        if not chunks:
            raise ValueError("音频切片列表为空")

        provider = (self.settings.asr_provider or "api").strip().lower()
        if provider == "local":
            return await self._transcribe_local(chunks)
        if provider == "gemini":
            return await self._transcribe_gemini(chunks)
        if provider != "api":
            raise ValueError(f"不支持的 ASR_PROVIDER: {provider}")

        if not self.settings.asr_api_key:
            raise RuntimeError("未配置 ASR_API_KEY，请在 .env 中填写语音识别 API Key")

        endpoint = f"{self.settings.asr_base_url.rstrip('/')}/audio/transcriptions"
        proxy = self.settings.proxy_url if self.settings.asr_use_proxy else None
        headers = {"Authorization": f"Bearer {self.settings.asr_api_key}"}

        texts: list[str] = []
        client_kwargs: dict = {"timeout": 120.0, "headers": headers}
        if self.transport is not None:
            client_kwargs["transport"] = self.transport
        elif proxy:
            client_kwargs["proxy"] = proxy

        async with httpx.AsyncClient(**client_kwargs) as client:
            for chunk in chunks:
                with chunk.open("rb") as f:
                    files = {"file": (chunk.name, f, "audio/mpeg")}
                    data = {"model": self.settings.asr_model}
                    try:
                        resp = await client.post(endpoint, data=data, files=files)
                    except httpx.HTTPError as exc:
                        raise RuntimeError(f"ASR 请求失败: {exc}") from exc
                if resp.status_code >= 400:
                    raise RuntimeError(f"ASR 接口报错 ({resp.status_code}): {resp.text[:300]}")
                try:
                    payload = resp.json()
                except ValueError as exc:
                    raise RuntimeError("ASR 返回格式异常") from exc
                if not isinstance(payload, dict):
                    raise RuntimeError("ASR 返回格式异常")
                text = (payload.get("text") or "").strip()
                if text:
                    texts.append(text)

        if not texts:
            raise RuntimeError("语音识别结果为空")
        return "\n".join(texts)

    async def _transcribe_local(self, chunks: list[Path]) -> str:
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise RuntimeError(
                "ASR_PROVIDER=local 需要安装 faster-whisper: pip install faster-whisper"
            ) from exc

        def _run() -> str:
            model = WhisperModel(self.settings.local_whisper_model, compute_type="int8")
            parts: list[str] = []
            for chunk in chunks:
                segments, _ = model.transcribe(str(chunk))
                parts.append(" ".join(seg.text.strip() for seg in segments if seg.text.strip()))
            return "\n".join(p for p in parts if p)

        result = await asyncio.to_thread(_run)
        if not result:
            raise RuntimeError("本地语音识别结果为空")
        return result

    async def _transcribe_gemini(self, chunks: list[Path]) -> str:
        api_key = self.settings.asr_api_key or self.settings.llm_api_key
        if not api_key:
            raise RuntimeError("未配置 LLM_API_KEY，无法使用 Gemini 语音识别")

        endpoint = f"{self.settings.llm_base_url.rstrip('/')}/chat/completions"
        proxy = self.settings.proxy_url if (self.settings.asr_use_proxy or self.settings.llm_use_proxy) else None
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        client_kwargs: dict = {"timeout": 180.0, "headers": headers}
        if self.transport is not None:
            client_kwargs["transport"] = self.transport
        elif proxy:
            client_kwargs["proxy"] = proxy

        texts: list[str] = []
        async with httpx.AsyncClient(**client_kwargs) as client:
            for chunk in chunks:
                audio_b64 = base64.b64encode(chunk.read_bytes()).decode("ascii")
                payload = {
                    "model": self.settings.llm_model,
                    "messages": [
                        {
                            "role": "user",
                            "content": [
                                {
                                    "type": "text",
                                    "text": "请将这段音频完整、准确地转录为文字。只输出转录后的纯文本内容，不要添加任何开场白、总结、标题或额外解释；如有多人对话请自然分段。",
                                },
                                {
                                    "type": "input_audio",
                                    "input_audio": {"data": audio_b64, "format": "mp3"},
                                },
                            ],
                        }
                    ],
                    "temperature": 0.1,
                }
                resp: httpx.Response | None = None
                for attempt in range(3):
                    try:
                        resp = await client.post(endpoint, json=payload)
                    except httpx.HTTPError as exc:
                        if attempt < 2:
                            await asyncio.sleep(2 * (attempt + 1))
                            continue
                        raise RuntimeError(f"Gemini ASR 请求失败: {exc}") from exc
                    if resp.status_code in (429, 503) and attempt < 2:
                        await asyncio.sleep(2 * (attempt + 1))
                        continue
                    break
                assert resp is not None
                if resp.status_code >= 400:
                    raise RuntimeError(f"Gemini ASR 接口报错 ({resp.status_code}): {resp.text[:300]}")
                try:
                    data = resp.json()
                except ValueError as exc:
                    raise RuntimeError("Gemini ASR 返回格式异常") from exc
                choices = data.get("choices") or [] if isinstance(data, dict) else []
                content = (
                    (choices[0].get("message", {}).get("content") or "").strip()
                    if choices
                    else ""
                )
                if content:
                    texts.append(content)

        if not texts:
            raise RuntimeError("Gemini 语音识别结果为空")
        return "\n".join(texts)
