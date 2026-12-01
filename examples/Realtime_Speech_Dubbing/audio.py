import io
import math
import subprocess
import wave

import numpy as np
from scipy.signal import resample_poly

from config import MIN_REFERENCE_SECONDS, SAMPLE_RATE


def normalize_audio(sample_rate: int, samples: np.ndarray) -> bytes:
    if samples.size == 0:
        return b""

    source_dtype = samples.dtype
    audio = samples.astype(np.float64)
    if audio.ndim == 2:
        audio = audio.mean(axis=1)
    elif audio.ndim != 1:
        raise ValueError("Audio samples must be a mono or multi-channel array")

    if np.issubdtype(source_dtype, np.integer):
        dtype_info = np.iinfo(source_dtype)
        audio /= max(abs(dtype_info.min), dtype_info.max)

    if sample_rate != SAMPLE_RATE:
        divisor = math.gcd(sample_rate, SAMPLE_RATE)
        audio = resample_poly(audio, SAMPLE_RATE // divisor, sample_rate // divisor)

    audio = np.clip(audio, -1.0, 1.0)
    return (audio * 32_767).astype("<i2").tobytes()


def validate_reference_pcm(pcm: bytes) -> float:
    if not pcm:
        raise ValueError("Reference audio is empty")
    if len(pcm) % 2:
        raise ValueError("Reference audio must contain complete 16-bit PCM samples")
    duration = len(pcm) / (SAMPLE_RATE * 2)
    if duration < MIN_REFERENCE_SECONDS:
        raise ValueError("Reference audio is too short")
    samples = np.frombuffer(pcm, dtype="<i2")
    if not np.any(samples != 0):
        raise ValueError("Reference audio is digital silence")
    return duration


def decode_mp3_to_pcm(mp3_bytes: bytes) -> bytes:
    """Decode a complete MP3 to mono 16 kHz little-endian signed 16-bit PCM."""
    if not mp3_bytes:
        raise ValueError("MP3 audio is empty")
    result = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "mp3",
            "-i",
            "pipe:0",
            "-f",
            "s16le",
            "-acodec",
            "pcm_s16le",
            "-ar",
            str(SAMPLE_RATE),
            "-ac",
            "1",
            "pipe:1",
        ],
        input=mp3_bytes,
        capture_output=True,
    )
    if result.returncode != 0:
        detail = result.stderr.decode("utf-8", errors="replace").strip()
        raise ValueError(f"Could not decode MP3 audio: {detail}")
    if not result.stdout or len(result.stdout) % 2:
        raise ValueError("Decoded MP3 audio has no complete PCM samples")
    return result.stdout


def pcm_to_wav(pcm: bytes) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(SAMPLE_RATE)
        audio.writeframes(pcm)
    return buffer.getvalue()
