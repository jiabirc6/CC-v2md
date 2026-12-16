# Video2MD

将抖音、X (Twitter)、YouTube 等平台视频链接转换为结构化、AI 友好的 Markdown 笔记。

## 本地快速启动 (Windows)

1. 确认已安装 Python 3.11+ 与 `ffmpeg`（`winget install Gyan.FFmpeg`）。
2. 安装依赖：
   ```powershell
   pip install -r requirements.txt
   ```
3. 复制环境变量模板并填写你的 ASR / LLM API Key：
   ```powershell
   copy .env.example .env
   ```
4. 启动服务：
   ```powershell
   python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
   ```
5. 浏览器打开 `http://127.0.0.1:8000`。

## 运行测试

```powershell
python -m pytest -v
```
