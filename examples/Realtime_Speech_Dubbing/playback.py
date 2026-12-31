import time
import wave
from collections import deque
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from audio import decode_mp3_to_pcm
from config import SAMPLE_RATE

PLAYBACK_END_GRACE_SECONDS = 0.25


@dataclass(frozen=True)
class CompletedAudio:
    sequence: int
    start_s: float | None
    end_s: float | None
    mp3: bytes


@dataclass(frozen=True)
class _PendingPlayback:
    path: str
    duration_s: float


class PlaybackQueue:
    def __init__(
        self,
        output_dir: str | Path,
        clock: Callable[[], float] = time.monotonic,
    ):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.clock = clock
        self._pending: deque[_PendingPlayback] = deque()
        self._current: _PendingPlayback | None = None
        self._current_started_at: float | None = None
        self._write_sequence = 0

    def enqueue(self, mp3_bytes: bytes) -> str:
        pcm = decode_mp3_to_pcm(mp3_bytes)
        duration_s = len(pcm) / (SAMPLE_RATE * 2)
        path = self.output_dir / (
            f"playback-{uuid4().hex}-{self._write_sequence:06d}.mp3"
        )
        self._write_sequence += 1
        temporary_path = path.with_suffix(".tmp")
        temporary_path.write_bytes(mp3_bytes)
        temporary_path.replace(path)
        self._pending.append(_PendingPlayback(str(path), duration_s))
        return str(path)

    def poll(self) -> str | None:
        now = self.clock()
        if self._current is not None:
            if self._current_started_at is None:
                return None
            release_after = self._current.duration_s + PLAYBACK_END_GRACE_SECONDS
            if now - self._current_started_at < release_after:
                return None
            self._current = None
        if not self._pending:
            return None
        self._current = self._pending.popleft()
        self._current_started_at = None
        return self._current.path

    def mark_playing(self, path: str):
        if (
            self._current is not None
            and Path(self._current.path).name == Path(path).name
            and self._current_started_at is None
        ):
            self._current_started_at = self.clock()

    def clear(self):
        self._pending.clear()
        self._current = None
        self._current_started_at = None


def combine_dubbed_chunks(
    chunks: Iterable[CompletedAudio], output_dir: str | Path
) -> str | None:
    ordered_chunks = sorted(chunks, key=lambda chunk: chunk.sequence)
    if not ordered_chunks:
        return None

    combined = bytearray()
    for chunk in ordered_chunks:
        pcm = decode_mp3_to_pcm(chunk.mp3)
        cursor = len(combined) // 2
        if chunk.start_s is not None:
            requested_start = max(0, int(chunk.start_s * SAMPLE_RATE))
            if requested_start > cursor:
                combined.extend(b"\x00\x00" * (requested_start - cursor))
        combined.extend(pcm)

    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    output_path = destination / f"combined-{uuid4().hex}.wav"
    with wave.open(str(output_path), "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(SAMPLE_RATE)
        audio.writeframes(combined)
    return str(output_path)
