# cc-v2md

将 **抖音、X (Twitter)、YouTube、B站** 等平台的视频链接（支持直接粘贴抖音分享口令）一键转换为结构化、AI 友好的 Markdown 笔记。

内置 **「岁寒四友 · 疏影红梅」** 水墨交互背景（宣纸日间 / 玄墨夜间双主题，点击左上角朱砂印章「梅」可拂起清风）。

---

## 核心特性

- **口令自动清洗**：直接粘贴抖音长段分享口令，自动提取 URL 并识别平台。
- **字幕优先 + YouTube 双重保障**：
  - YouTube 等带字幕视频优先直接提取字幕秒出；
  - 若部署在云服务器（如机房 IP）遇到 YouTube `Sign in to confirm you're not a bot` 风控拦截，且配置了 Google Gemini（`LLM_BASE_URL` 包含 `generativelanguage.googleapis.com`），系统会**自动降级为 `YouTube oembed` 获取标题作者 + Gemini 原生直读公开 YouTube 视频**，无需繁琐维护 `cookies.txt` 即可稳定转写。
- **支持 3 种 ASR 后端**：
  - `gemini`（推荐）：直接复用 Gemini Key 进行云端音频听写，10~20 秒出稿，几乎不占服务器 CPU。
  - `api`：兼容任意 OpenAI `/audio/transcriptions` 接口（如硅基流动 `SenseVoiceSmall`、Groq Whisper）。
  - `local`：离线 `faster-whisper`，零 API 费用。
- **4 种输出模板（支持随时切换重新整理）**：
  - 📝 **标准笔记**：一句话摘要 + 核心要点 + 关键概念与金句 + 完整逐字稿
  - 🤖 **AI 喂料版**：高信息密度、去寒暄废话，专为喂给其他 AI 做上下文设计
  - ✨ **逐字稿精校**：保留全部细节，自动纠错、分段并加小标题
  - 📄 **仅逐字稿**：跳过 AI 总结，最快速度提取原话
- **开箱即用**：SSE 实时 4 步进度条、历史记录搜索与平台筛选、一键复制/下载 `.md`、支持导出到本地目录（如 Obsidian）、支持 `/?url=...` 快捷参数直达、支持可选 `ACCESS_PASSWORD` 访问口令保护。

---

## 方式一：Docker Compose 一键部署（推荐）

### 1. 克隆仓库并创建配置文件

```bash
git clone https://github.com/jiabirc6/video2md.git
cd video2md
cp .env.example .env
```

### 2. 编辑 `.env`

最省心的 **Google Gemini 一体化配置**（只需填一个 `LLM_API_KEY`，语音听写与 AI 总结共用）：

```ini
ASR_PROVIDER=gemini
LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai
LLM_API_KEY=你的_Gemini_API_Key
LLM_MODEL=gemini-3.5-flash-lite
LLM_USE_PROXY=false   # 国内服务器如需走代理，改为 true 并填写 HTTP_PROXY/HTTPS_PROXY

# 公网部署建议设置访问口令，留空则免密访问
ACCESS_PASSWORD=
```

### 3. 启动服务

```bash
docker compose up -d --build
```

启动后浏览器访问 `http://你的服务器IP:8000` 即可使用（如需修改端口，在 `.env` 中调整 `PORT=`）。

> **提示（YouTube / 抖音风控说明）**：
> - 如果你使用的是上方推荐的 **Google Gemini 一体化配置**，YouTube 遇到机房 IP 机器人拦截时会自动走 `oembed + Gemini 原生直读` 兜底，通常**无需配置 `cookies.txt`** 即可直接转写公开视频。
> - 若使用非 Gemini 的大模型后端，或需要抓取特定登录态视频，可在本地浏览器导出 Netscape 格式 `cookies.txt` 放到项目根目录，取消 `docker-compose.yml` 中 `cookies.txt` 挂载行的注释，并在 `.env` 设置 `COOKIES_FILE=/app/cookies.txt` 后执行 `docker compose up -d`。

---

## 方式二：本地源码运行（Windows / macOS / Linux）

1. 确保已安装 **Python 3.11+** 与 **ffmpeg**（Windows 可执行 `winget install Gyan.FFmpeg`）。
2. 安装依赖：
   ```bash
   pip install -r requirements.txt
   ```
3. 复制并编辑配置文件：
   ```bash
   cp .env.example .env
   ```
   > 若在国内本地运行且使用 Gemini / 访问 YouTube 与 X，请在 `.env` 中填写本地代理地址（如 `HTTP_PROXY=http://127.0.0.1:7890`、`HTTPS_PROXY=http://127.0.0.1:7890`）并设 `LLM_USE_PROXY=true`。
4. 启动服务：
   ```bash
   python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
   ```
5. 打开 `http://127.0.0.1:8000`。

---

## 运行测试

```bash
python -m pytest -v
```

---

## 致谢

- 界面水墨梅花背景引擎移植自「岁寒四友 / winter-trio」主题（MIT License，详见 [web/NOTICE.txt](web/NOTICE.txt)）。
