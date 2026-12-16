from app.transcriber.audio import compute_chunk_seconds


def test_compute_chunk_seconds_respects_max_mb():
    seconds = compute_chunk_seconds(max_mb=24, bitrate_kbps=64)
    assert 600 <= seconds <= 2800
