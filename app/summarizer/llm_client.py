import asyncio
import httpx

from app.config import Settings
from app.extractor.base import MediaInfo

PROMPT_TEMPLATES: dict[str, str] = {
    "standard": """你是一个擅长信息提炼的知识整理助手。请将提供的视频逐字稿整理成结构清晰、信息密度高、方便人类阅读也方便 AI 检索的 Markdown 笔记。
要求：
1. 忠实于原视频内容，不编造事实；顺手修正明显同音错别字。
2. 严格按以下 Markdown 结构输出（不要重复输出一级标题或 YAML frontmatter）：
## 一句话摘要
（用 1-2 句话概括视频核心结论）

## 核心要点
- 分条列出最关键的观点、方法或步骤

## 关键概念与金句
- 提炼值得记住的术语、数据或原话金句（若无明显金句可省略此节）
""",
    "ai_feed": """你是一个面向大模型的上下文提炼器。请把视频逐字稿压缩成极高信息密度、零寒暄废话的 AI 喂料 Markdown，方便直接作为 Prompt 上下文喂给其他 AI。
要求：
1. 去除口水话、寒暄、重复垫词，只保留客观事实、逻辑链条、方法论、具体参数与结论。
2. 严格按以下结构输出（不要重复输出一级标题或 YAML frontmatter）：
## 核心结论
- 直接给出可复用的结论与判断

## 事实与方法论拆解
- 按逻辑分点列出（尽量保留具体数字、工具名、步骤和因果关系）

## 关键术语与实体
- 列出文中涉及的重要人名、产品、模型、概念或参考资源（若无则省略）
""",
    "polish": """你是一个专业的文字编辑。请对视频逐字稿进行“不删减核心细节”的精校排版。
要求：
1. 保留原视频绝大部分信息与细节，不要过度压缩成几条干瘪总结。
2. 修正明显同音错别字与口吃重复，补全标点符号，按语义划分为清晰的段落并加上 `## 小标题`。
3. 开头用 `## 内容概览` 用 1-2 句话概括主题，随后按主题分段呈现精校后的内容（不要重复输出一级标题或 YAML frontmatter）。
""",
}

SYSTEM_PROMPT = PROMPT_TEMPLATES["standard"]


class LLMClient:
    def __init__(
        self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None
    ) -> None:
        self.settings = settings
        self.transport = transport

    async def summarize(
        self, media: MediaInfo, transcript: str, style: str = "standard"
    ) -> str:
        if not self.settings.llm_api_key:
            raise RuntimeError("未配置 LLM_API_KEY")

        system_prompt = PROMPT_TEMPLATES.get(style, PROMPT_TEMPLATES["standard"])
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
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ],
            "temperature": 0.3,
        }

        client_kwargs: dict = {"timeout": 120.0, "headers": headers}
        if self.transport is not None:
            client_kwargs["transport"] = self.transport
        elif proxy:
            client_kwargs["proxy"] = proxy

        resp: httpx.Response | None = None
        async with httpx.AsyncClient(**client_kwargs) as client:
            for attempt in range(2):
                try:
                    resp = await client.post(endpoint, json=payload)
                except httpx.HTTPError as exc:
                    if attempt == 0:
                        await asyncio.sleep(1.5)
                        continue
                    raise RuntimeError(f"LLM 请求失败: {exc}") from exc
                if resp.status_code in (429, 503) and attempt == 0:
                    await asyncio.sleep(2.0)
                    continue
                break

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
