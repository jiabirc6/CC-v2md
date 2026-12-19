# cc-v2md

将 **抖音、X (Twitter)、YouTube、B站** 等平台的视频链接（支持直接粘贴抖音分享口令）一键转换为结构化、AI 友好的 Markdown 笔记，并支持 **抖音 / X 视频按需预览与 MP4 导出**。

内置 **「岁寒四友 · 疏影红梅」** 水墨交互背景（宣纸日间 / 玄墨夜间双主题，专属 **「疏影无界」散落红梅 SVG Logo** 与 **红梅方印 Favicon**，点击左上角 Logo 可拂起清风吹落梅瓣）。

---

## 核心特性

### 1. 多用户系统 & 严格 BYOK（自带 API Key）
- **账号与数据完全隔离**：基于 SQLite + `HttpOnly` 数据库会话 + `scrypt` 随机盐密码哈希；每个用户仅能查看和管理自己的历史任务与视频缓存，所有接口强制校验归属权。
- **邀请码 / 自由注册一键切换**：管理员可在后台 **「👥 管理」** 弹窗实时切换注册模式（无需改 `.env`、无需重启服务），并支持 **一键生成一次性邀请码**（`MEI-XXXX-XXXX`，自动复制、防复用、可删除）。
- **注册安全防护**：
  - 密码强度校验：**至少 8 位，且必须同时包含大写字母和小写字母**；
  - 内置 **水墨风 SVG 图形验证码**：纯标准库生成（无第三方依赖），5 分钟有效、一次性核销、点击刷新。
- **个人模型配置（加密存储）**：
  - 支持两种模式：**① Gemini 一体化（推荐）**（1 个 Key 同时搞定音频听写 + AI 总结）与 **② 自定义 LLM + 独立 ASR**（如 DeepSeek + 硅基流动 `SenseVoiceSmall` / Groq Whisper）；
  - API Key 采用 `SHA256-CTR + HMAC-SHA256` 加密落库、接口脱敏展示（如 `AIza****9999`），内置 **「🔌 测试连接」** 与 **防 SSRF 公网 URL 校验**；
  - 普通用户严格自备 Key（未配置时仍可免费使用「仅获取视频」）；管理员账号可勾选复用服务端 `.env` 默认配置。
- **轻量管理员面板**：查看所有用户、角色、状态、任务数、最近登录时间，支持创建账号、停用/启用（立即踢出在线会话）、重置密码、切换注册模式及管理邀请码。

### 2. 抖音 / X 视频按需预览与导出
- **双模式供需选择**：输入区并列提供 **「🎬 仅获取视频」**（不耗 API 额度）与 **「开始转换」**（文字转录）；`video_only` 任务也可在紧凑卡片上一键升级为 **「📝 转文字笔记」**。
- **紧凑预览卡片（按需加载）**：默认不占首屏高度，点击 **「▶ 加载视频」** 后展开 `<video controls>` 播放器，支持 HTTP `Range`（206）拖拽进度条、**720p / 1080p** 画质切换与一键导出 `.mp4`。
- **VPS 自动清理缓存**：
  - 默认 **2GB LRU 容量上限**（`VIDEO_CACHE_MAX_MB=2048`）+ **15 天过期 TTL 自动清理**（`VIDEO_CACHE_TTL_DAYS=15`）；
  - 服务启动及每 6 小时自动巡检清理，删除任务时同步清理对应缓存文件；抖音文字转录时自动复用无水印 `.mp4` 缓存。

### 3. 视频转 Markdown 笔记
- **口令自动清洗**：直接粘贴抖音长段分享口令，自动提取 URL 并识别平台。
- **字幕优先 + YouTube 双重保障**：带字幕视频优先提取字幕秒出；遇 YouTube 风控拦截且配置 Gemini 时自动降级为 `oembed + Gemini 原生直读`。
- **支持 3 种 ASR 后端**：`gemini`（推荐）、`api`（兼容 OpenAI `/audio/transcriptions`）、`local`（离线 `faster-whisper`）。
- **4 种输出模板（支持随时切换重新整理）**：
  - 📝 **标准笔记** / 🤖 **AI 喂料版** / ✨ **逐字稿精校** / 📄 **仅逐字稿**
- **开箱即用**：SSE 实时 4 步进度条、历史记录搜索与平台筛选、一键复制/下载 `.md`、支持导出到本地目录（如 Obsidian）、支持 `/?url=...` 快捷参数直达。

---

## 方式一：Docker Compose 一键部署（推荐）

### 1. 克隆仓库并创建配置文件

```bash
git clone https://github.com/jiabirc6/video2md.git
cd video2md
cp .env.example .env
```

### 2. 编辑 `.env`

```ini
# 管理员初始化（首次启动库内无用户时自动创建管理员并接管历史记录；留空则由首个网页注册用户成为管理员）
ADMIN_USERNAME=admin
ADMIN_PASSWORD=
# 固定邀请码（可选，英文逗号分隔多个；也支持在管理员后台一键生成一次性邀请码）
INVITE_CODE=
# API Key 加密主密钥（留空则自动生成并持久化至 data/.secret_key）
SECRET_KEY=
SESSION_TTL_DAYS=30

# 视频预览与缓存（当前支持抖音 / X）
VIDEO_CACHE_MAX_MB=2048
VIDEO_CACHE_TTL_DAYS=15
DEFAULT_VIDEO_QUALITY=720p

# 服务端默认模型（可选，仅勾选复用默认配置的管理员使用）
ASR_PROVIDER=gemini
LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai
LLM_API_KEY=你的_Gemini_API_Key
LLM_MODEL=gemini-3.5-flash-lite
LLM_USE_PROXY=false   # 国内服务器如需走代理，改为 true 并填写 HTTP_PROXY/HTTPS_PROXY
```

### 3. 启动服务

```bash
docker compose up -d --build
```

启动后浏览器访问 `http://你的服务器IP:8000` 即可使用（如需修改端口，在 `.env` 中调整 `PORT=`）。

> **提示（YouTube / 抖音风控说明）**：
> - 使用 **Google Gemini 一体化配置**时，YouTube 遇到机房 IP 机器人拦截会自动走 `oembed + Gemini 原生直读` 兜底，通常无需配置 `cookies.txt`。
> - 若需抓取特定登录态视频，可在本地浏览器导出 Netscape 格式 `cookies.txt` 放到项目根目录，取消 `docker-compose.yml` 中 `cookies.txt` 挂载行的注释，并在 `.env` 设置 `COOKIES_FILE=/app/cookies.txt` 后执行 `docker compose up -d`。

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
   > 若在国内本地运行且访问 Gemini / YouTube / X，请在 `.env` 中填写本地代理地址（如 `HTTP_PROXY=http://127.0.0.1:7890`、`HTTPS_PROXY=http://127.0.0.1:7890`）并设 `LLM_USE_PROXY=true`。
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
