"""Writes call audio to disk and exports the final recording to mp3 via ffmpeg."""

import asyncio
import wave
from pathlib import Path

FFMPEG_BIN = Path(__file__).resolve().parent.parent / ".bin" / "ffmpeg"


def _write_wav(path: Path, audio: bytes, sample_rate: int, num_channels: int) -> None:
    with wave.open(str(path), "wb") as wf:
        wf.setsampwidth(2)  # AudioBufferProcessor emits 16-bit PCM
        wf.setnchannels(num_channels)
        wf.setframerate(sample_rate)
        wf.writeframes(audio)


async def save_call_recording(call_dir: Path, audio: bytes, sample_rate: int, num_channels: int) -> Path:
    """Write the raw call audio as WAV, then export to mp3. Returns the mp3 path."""
    call_dir.mkdir(parents=True, exist_ok=True)
    raw_wav = call_dir / "raw_call.wav"
    _write_wav(raw_wav, audio, sample_rate, num_channels)

    mp3_path = call_dir / "full_call.mp3"
    proc = await asyncio.create_subprocess_exec(
        str(FFMPEG_BIN),
        "-y",
        "-i",
        str(raw_wav),
        "-codec:a",
        "libmp3lame",
        "-qscale:a",
        "4",
        str(mp3_path),
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.DEVNULL,
    )
    await proc.wait()
    return mp3_path
