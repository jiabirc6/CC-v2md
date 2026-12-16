import asyncio
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.transcriber import audio
from app.transcriber.audio import (
    DEFAULT_BITRATE_KBPS,
    _run_cmd,
    check_ffmpeg,
    compute_chunk_seconds,
    prepare_audio_chunks,
)


def test_compute_chunk_seconds_respects_max_mb():
    seconds = compute_chunk_seconds(max_mb=24, bitrate_kbps=DEFAULT_BITRATE_KBPS)
    assert 600 <= seconds <= 2800


def test_check_ffmpeg(monkeypatch):
    monkeypatch.setattr(audio.shutil, "which", lambda name: "C:/ffmpeg/bin/ffmpeg.exe")
    assert check_ffmpeg() is True

    monkeypatch.setattr(audio.shutil, "which", lambda name: None)
    assert check_ffmpeg() is False


def test_run_cmd_uses_utf8_encoding(monkeypatch):
    captured = {}

    def fake_run(cmd, **kwargs):
        captured["kwargs"] = kwargs
        return SimpleNamespace(returncode=0, stderr="")

    monkeypatch.setattr(audio.subprocess, "run", fake_run)
    _run_cmd(["ffmpeg", "-version"])

    assert captured["kwargs"]["encoding"] == "utf-8"
    assert captured["kwargs"]["errors"] == "replace"


def test_prepare_audio_chunks_raises_when_ffmpeg_missing(monkeypatch, tmp_path):
    input_file = tmp_path / "input.mp4"
    input_file.write_bytes(b"video")
    monkeypatch.setattr(audio, "check_ffmpeg", lambda: False)

    with pytest.raises(RuntimeError, match="ffmpeg"):
        asyncio.run(prepare_audio_chunks(input_file, tmp_path / "work"))


def test_prepare_audio_chunks_raises_when_input_missing(monkeypatch, tmp_path):
    monkeypatch.setattr(audio, "check_ffmpeg", lambda: True)
    missing = tmp_path / "missing.mp4"

    with pytest.raises(FileNotFoundError, match="输入音频文件不存在"):
        asyncio.run(prepare_audio_chunks(missing, tmp_path / "work"))


def test_prepare_audio_chunks_returns_single_file_under_max_mb(monkeypatch, tmp_path):
    input_file = tmp_path / "input.mp4"
    input_file.write_bytes(b"video")
    work_dir = tmp_path / "nested" / "work"

    monkeypatch.setattr(audio, "check_ffmpeg", lambda: True)
    calls = []

    def fake_run_cmd(cmd):
        calls.append(cmd)
        Path(cmd[-1]).write_bytes(b"a" * 1024)

    monkeypatch.setattr(audio, "_run_cmd", fake_run_cmd)

    chunks = asyncio.run(prepare_audio_chunks(input_file, work_dir, max_mb=1))
    assert work_dir.is_dir()
    assert chunks == [work_dir / "normalized.mp3"]
    assert len(calls) == 1
    assert f"{DEFAULT_BITRATE_KBPS}k" in calls[0]


def test_prepare_audio_chunks_splits_when_exceeding_max_mb(monkeypatch, tmp_path):
    input_file = tmp_path / "input.mp4"
    input_file.write_bytes(b"video")
    work_dir = tmp_path / "work"

    monkeypatch.setattr(audio, "check_ffmpeg", lambda: True)
    calls = []

    def fake_run_cmd(cmd):
        calls.append(cmd)
        if "segment" not in cmd:
            (work_dir / "normalized.mp3").write_bytes(b"a" * (2 * 1024 * 1024))
        else:
            (work_dir / "chunk_000.mp3").write_bytes(b"chunk0")
            (work_dir / "chunk_001.mp3").write_bytes(b"chunk1")

    monkeypatch.setattr(audio, "_run_cmd", fake_run_cmd)

    chunks = asyncio.run(prepare_audio_chunks(input_file, work_dir, max_mb=1))
    assert len(calls) == 2
    assert chunks == [work_dir / "chunk_000.mp3", work_dir / "chunk_001.mp3"]
