import asyncio
from pathlib import Path
import shutil
import subprocess

DEFAULT_BITRATE_KBPS = 64


def check_ffmpeg() -> bool:
    """Return True if ffmpeg is available on PATH."""
    return shutil.which("ffmpeg") is not None


def compute_chunk_seconds(
    max_mb: int = 24, bitrate_kbps: int = DEFAULT_BITRATE_KBPS
) -> int:
    """Compute segment duration in seconds staying comfortably under max_mb."""
    bytes_per_sec = (bitrate_kbps * 1000) / 8
    raw_seconds = int((max_mb * 1024 * 1024 * 0.8) / bytes_per_sec)
    return max(300, min(raw_seconds, 2400))


def _run_cmd(cmd: list[str]) -> None:
    """Run a subprocess command and raise RuntimeError on non-zero exit."""
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg 执行失败: {proc.stderr.strip()[:400]}")


async def prepare_audio_chunks(
    input_path: Path, work_dir: Path, max_mb: int = 24
) -> list[Path]:
    """Convert media to 16kHz mono mp3 and split into chunks if larger than max_mb."""
    if not check_ffmpeg():
        raise RuntimeError("未检测到 ffmpeg，请先安装 ffmpeg 并加入系统 PATH")
    if not input_path or not input_path.is_file():
        raise FileNotFoundError(f"输入音频文件不存在: {input_path}")

    work_dir.mkdir(parents=True, exist_ok=True)
    mp3_path = work_dir / "normalized.mp3"
    await asyncio.to_thread(
        _run_cmd,
        [
            "ffmpeg",
            "-y",
            "-i",
            str(input_path),
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-b:a",
            f"{DEFAULT_BITRATE_KBPS}k",
            str(mp3_path),
        ],
    )

    max_bytes = max_mb * 1024 * 1024
    if mp3_path.stat().st_size <= max_bytes:
        return [mp3_path]

    chunk_sec = compute_chunk_seconds(
        max_mb=max_mb, bitrate_kbps=DEFAULT_BITRATE_KBPS
    )
    pattern = str(work_dir / "chunk_%03d.mp3")
    await asyncio.to_thread(
        _run_cmd,
        [
            "ffmpeg",
            "-y",
            "-i",
            str(mp3_path),
            "-f",
            "segment",
            "-segment_time",
            str(chunk_sec),
            "-c",
            "copy",
            pattern,
        ],
    )
    chunks = sorted(work_dir.glob("chunk_*.mp3"))
    return chunks if chunks else [mp3_path]
