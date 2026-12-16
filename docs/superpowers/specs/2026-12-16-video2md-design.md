# Video2MD 设计文档

- **日期**: 2026-12-16
- **项目路径**: `E:\cc-video`
- **目标**: 构建一个响应式 Web 应用，支持将抖音、X（Twitter）、YouTube 等平台的视频链接（含分享口令）转换为结构化、AI 友好的 Markdown 文档。

---

## 1. 需求与范围

### 1.1 核心目标
- 用户在手机或电脑浏览器打开 Web 页面，粘贴视频链接或分享口令（如抖音口令）。
- 系统自动识别平台、提取字幕或音频、通过语音识别（ASR）转写逐字稿，再调用大模型整理为结构化 Markdown。
- 页面实时展示处理进度，支持 Markdown 渲染预览、源码查看、一键复制、下载 `.md` 文件、本地历史记录查询，以及导出到指定本地目录（如 Obsidian 笔记库）。

### 1.2 运行与部署策略
- **第一阶段**：在当前 Windows 11 环境本地开发并跑通（支持通过本地代理 `http://127.0.0.1:7890` 访问 YouTube / X）。
- **第二阶段**：通过清晰的配置与目录边界，预留一键打包 Docker 部署到 NAS / 服务器的能力。

---

## 2. 系统架构与模块设计

项目采用 **FastAPI 后端 + 零构建静态前端 + SQLite** 的单服务架构，由 FastAPI 统一托管 API 与前端页面。

### 2.1 模块划分

1. **配置模块 (`app/config.py`)**
   - 基于 `.env` 加载配置（提供 `.env.example` 模板）。
   - 核心配置项：
     - 服务端口与临时目录、SQLite 数据库路径
     - `HTTP_PROXY` / `HTTPS_PROXY`（仅对境外平台及海外 API 按需启用，国内平台直连）
     - ASR 配置：`ASR_PROVIDER`（`api` / `local`）、`ASR_BASE_URL`、`ASR_API_KEY`、`ASR_MODEL`、`LOCAL_WHISPER_MODEL`
     - LLM 配置：`LLM_BASE_URL`、`LLM_API_KEY`、`LLM_MODEL`
     - 导出配置：`EXPORT_DIR`（可选本地导出目录）、`AUTO_EXPORT`（是否自动写入）

2. **链接解析与媒体提取 (`app/extractor/`)**
   - `url_parser.py`：正则清洗分享文本（如抖音口令），提取 URL 并识别平台类型（`douyin` / `youtube` / `x` / `bilibili` / `generic`）。
   - `base.py`：定义统一接口 `MediaInfo`（`title`, `author`, `platform`, `url`, `duration`, `subtitles_text`, `audio_path`）与抽象基类 `BaseExtractor`。
   - `ytdlp_extractor.py`：基于 `yt-dlp` 实现 YouTube、X、B站等平台提取；优先检查并下载字幕（VTT/SRT 转纯文本），无可用字幕时下载最佳音频流；支持读取代理配置与可选 `cookies.txt`。
   - `douyin_extractor.py`：处理 `v.douyin.com` 短链重定向，解析视频元信息与音频/视频流（国内直连不走代理），支持可选 `cookies.txt` 应对风控。

3. **音频处理与语音转写 (`app/transcriber/`)**
   - `audio.py`：调用 `ffmpeg` 将输入媒体转为 16kHz 单声道 `.mp3`；若文件超过单次 API 上传上限（默认 24MB），按固定时长自动切片并在转写后拼接。
   - `asr_client.py`：统一 ASR 接口 `transcribe(audio_path) -> TranscriptResult`（含带时间戳片段与纯文本）。
     - `api` 模式：调用 OpenAI 兼容 `/audio/transcriptions` 接口（兼容硅基流动 SenseVoice、Groq Whisper、OpenAI Whisper）。
     - `local` 模式：预留 `faster-whisper` 本地推理实现。

4. **AI 结构化整理 (`app/summarizer/`)**
   - `llm_client.py`：调用 OpenAI 兼容 `/chat/completions` 接口，传入视频元信息与逐字稿，生成结构化内容。
   - `markdown_builder.py`：组装标准化的 AI 友好 Markdown，包含：
     - YAML Frontmatter（`title`, `author`, `platform`, `source_url`, `duration`, `created_at`, `tags`）
     - 一句话摘要
     - 核心要点与章节大纲
     - 关键概念 / 金句提炼
     - 完整清洗后逐字稿

5. **任务调度与流水线 (`app/pipeline/`)**
   - `runner.py`：使用 `asyncio` 后台执行转换流水线，维护任务状态机：`pending` -> `extracting` -> `transcribing` -> `summarizing` -> `completed` / `partial` / `failed`。
   - 通过内存事件广播支持 SSE（`GET /api/tasks/{task_id}/events`）实时向前端推送阶段进度与日志。
   - 无论成功或失败，在 `finally` 中清理临时下载的音视频与切片文件。

6. **存储与导出 (`app/storage/`)**
   - `db.py`：SQLite 持久化存储任务记录（`id`, `raw_input`, `url`, `platform`, `title`, `author`, `status`, `error_message`, `transcript`, `markdown`, `created_at`, `updated_at`）。
   - `exporter.py`：安全生成文件名（过滤非法字符），将 `.md` 写入配置的 `EXPORT_DIR`。

7. **Web API 与静态前端 (`app/main.py` & `web/`)**
   - API 端点：
     - `POST /api/tasks`：提交链接或口令，创建转换任务
     - `GET /api/tasks`：获取历史任务列表
     - `GET /api/tasks/{id}`：获取任务详情与 Markdown 结果
     - `GET /api/tasks/{id}/events`：SSE 实时进度流
     - `POST /api/tasks/{id}/resummarize`：基于已有逐字稿重新调用 AI 整理
     - `POST /api/tasks/{id}/export`：导出 `.md` 到配置的本地目录
     - `DELETE /api/tasks/{id}`：删除历史记录
   - 前端（`web/index.html`、`web/app.js`、`web/style.css`）：响应式单页应用，支持手机与桌面端浏览，提供口令粘贴提交、实时进度展示、Markdown 渲染/源码切换、一键复制、下载 `.md`、导出到本地目录及历史记录侧边栏。

---

## 3. 错误处理与兜底策略

- **无效输入**：无法从输入文本中提取 URL 时，接口直接返回 `400`，前端即时提示。
- **平台风控/网络异常**：捕获 `yt-dlp` 与 HTTP 请求异常，向前端返回可理解的错误原因（如“需要配置 cookies.txt”或“代理连接失败”）。
- **AI 整理失败降级**：若逐字稿已成功生成但 LLM 接口失败，任务状态置为 `partial`，仍生成包含元信息和完整逐字稿的基础 Markdown，用户可在前端点击“重新整理”。
- **环境自检**：启动时检查 `ffmpeg` 是否可用并在控制台给出明确提示。

---

## 4. 测试策略

- **单元测试 (`tests/`)**：
  - `test_url_parser.py`：验证抖音口令、X、YouTube、B站及异常文本的提取与平台识别。
  - `test_markdown_builder.py`：验证 YAML Frontmatter、无摘要降级模板及文件名安全清洗。
  - `test_storage.py`：验证 SQLite CRUD 与本地目录导出。
  - `test_api.py`：使用 FastAPI `TestClient` 与 Mock 流水线验证任务创建、历史查询与错误处理。
- **本地冒烟验证**：启动服务后，在浏览器分别测试文本提交、SSE 进度推送、结果预览与导出。

---

## 5. 目录结构

```text
E:\cc-video\
├── app\
│   ├── __init__.py
│   ├── main.py
│   ├── config.py
│   ├── extractor\
│   │   ├── __init__.py
│   │   ├── base.py
│   │   ├── url_parser.py
│   │   ├── ytdlp_extractor.py
│   │   └── douyin_extractor.py
│   ├── transcriber\
│   │   ├── __init__.py
│   │   ├── audio.py
│   │   └── asr_client.py
│   ├── summarizer\
│   │   ├── __init__.py
│   │   ├── llm_client.py
│   │   └── markdown_builder.py
│   ├── storage\
│   │   ├── __init__.py
│   │   ├── db.py
│   │   └── exporter.py
│   └── pipeline\
│       ├── __init__.py
│       └── runner.py
├── web\
│   ├── index.html
│   ├── app.js
│   └── style.css
├── tests\
│   ├── test_url_parser.py
│   ├── test_markdown_builder.py
│   ├── test_storage.py
│   └── test_api.py
├── docs\
│   └── superpowers\
│       └── specs\
│           └── 2026-12-16-video2md-design.md
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```
