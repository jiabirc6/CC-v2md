import httpx

from app.config import Settings
from app.extractor.base import MediaInfo

SYSTEM_PROMPT = """你是一个擅长信息提炼的知识整理助手。请将提供的视频逐字稿整理成结构清晰、信息密度高、方便人类阅读也方便 AI 检索的 Markdown 笔记。
要求：
1. 忠实于原视频内容，不编造事实；顺手修正明显同音错别字。
2. 严格按以下 Markdown 结构输出（不要重复输出一级标题或 YAML frontmatter）：
## 一句话摘要
（用 1-2 句话概括视频核心结论）

## 核心要点
- 分条列出最关键的观点、方法或步骤

## 关键概念与金句
- 提炼值得记住的术语、数据或原话金句（若无明显金句可省略此节）
"""


class LLMClient:
    def __init__(
        self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None
    ) -> None:
        self.settings = settings
        self.transport = transport

    async def summarize(self, media: MediaInfo, transcript: str) -> str:
        if not self.settings.llm_api_key:
            raise RuntimeError("未配置 LLM_API_KEY")

        endpoint = f"{self.settings.llm_base_url.rstrip('/')}/chat/completions"
        proxy = self.settings.proxy_url if self.settings.llm_use_proxy else None
        headers = {
            "Authorization": f"Bearer {self.settings.llm_api_key}",
            "Content-Type": "application/json",
        }
        user_content = (
            f"视频标题：{media.title}\n"
            f"作者：{media.author}\n"
            f"平台：{media.platform}\n\n"
            f"以下是逐字稿内容：\n{transcript[:30000]}"
        )
        payload = {
            "model": self.settings.llm_model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_content},
            ],
            "temperature": 0.3,
        }

        client_kwargs: dict = {"timeout": 120.0, "headers": headers}
        if self.transport is not None:
            client_kwargs["transport"] = self.transport
        elif proxy:
            client_kwargs["proxy"] = proxy

        try:
            async with httpx.AsyncClient(**client_kwargs) as client:
                resp = await client.post(endpoint, json=payload)
        except httpx.HTTPError as exc:
            raise RuntimeError(f"LLM 请求失败: {exc}") from exc

        if resp.status_code >= 400:
            raise RuntimeError(f"LLM 接口报错 ({resp.status_code}): {resp.text[:300]}")

        try:
            data = resp.json()
        except ValueError as exc:
            raise RuntimeError("LLM 返回格式异常") from exc
        if not isinstance(data, dict):
            raise RuntimeError("LLM 返回格式异常")

        choices = data.get("choices") or []
        if not choices:
            raise RuntimeError("LLM 返回内容为空")
        content = (choices[0].get("message", {}).get("content") or "").strip()
        if not content:
            raise RuntimeError("LLM 返回内容为空")
        return content
