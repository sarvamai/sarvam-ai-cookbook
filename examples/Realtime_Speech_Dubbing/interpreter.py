import asyncio
import json
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from sarvamai import (
    RealtimeError,
    RealtimeTranscriptFinal,
    RealtimeTranscriptPartial,
    RealtimeVadSpeechEnd,
    RealtimeVadSpeechStart,
)

from audio import normalize_audio, pcm_to_wav
from config import (
    DEFAULT_MAX_REFERENCE_SECONDS,
    DEFAULT_PAUSE_SECONDS,
    FINAL_TIMEOUT_SECONDS,
    MAX_REFERENCE_SECONDS,
    SAMPLE_RATE,
)
from playback import CompletedAudio, combine_dubbed_chunks
from sarvam_streams import SaarasRealtime, VoiceCloningClient
from translation import GemmaTranslator

logger = logging.getLogger(__name__)

# Documented Saaras server default: 300 ms prefix padding.
VAD_PREFIX_PADDING_SAMPLES = int(0.300 * SAMPLE_RATE)
IST = ZoneInfo("Asia/Kolkata")
TIMING_EVENTS = (
    "vad_end",
    "final_transcript",
    "translation_start",
    "translation_end",
    "tts_start",
    "tts_end",
)
INSUFFICIENT_CREDITS_MESSAGE = "Sarvam API credits exhausted. Your Sarvam AI account does not have sufficient API credits to complete this request. Please check your account balance and add credits through the Sarvam AI Dashboard."


class InsufficientCreditsError(Exception):
    pass


def _is_insufficient_quota_response(response):
    if type(response).__name__ == "InsufficientCreditsError" and str(response) == INSUFFICIENT_CREDITS_MESSAGE:
        return True
    response_object = getattr(response, "response", response)
    if getattr(response, "status_code", None) == 402 or getattr(response_object, "status_code", None) == 402:
        return True
    try:
        payload = response_object if isinstance(response_object, dict) else response_object.json()
    except (AttributeError, ValueError):
        payload = getattr(response, "body", getattr(response_object, "body", None))
        if isinstance(payload, (str, bytes, bytearray)):
            try:
                payload = json.loads(payload)
            except (TypeError, ValueError):
                return False
    if not isinstance(payload, dict):
        return False
    error = payload.get("error")
    codes = [payload.get("code"), payload.get("error_code")]
    codes.extend((getattr(response, "code", None), getattr(response, "type", None), getattr(response, "error_code", None)))
    if isinstance(error, dict):
        codes.extend((error.get("code"), error.get("type")))
    return "insufficient_quota_error" in codes


@dataclass(frozen=True)
class FinalTranscript:
    index: int
    text: str
    language: str | None
    start_s: float | None = None
    end_s: float | None = None


class TranscriptStore:
    def __init__(self):
        self._partials: dict[int, FinalTranscript] = {}
        self._finals: dict[int, FinalTranscript] = {}

    def partial(self, index, text, language=None):
        self._partials[index] = FinalTranscript(index, text, language)

    def final(self, index, text, language=None, start_s=None, end_s=None):
        self._finals[index] = FinalTranscript(
            index, text, language, start_s=start_s, end_s=end_s
        )

    def fallback(self, index) -> FinalTranscript | None:
        return self._finals.get(index) or self._partials.get(index)

    def latest_text(self) -> str:
        indexes = set(self._partials) | set(self._finals)
        if not indexes:
            return ""
        latest = self.fallback(max(indexes))
        return latest.text if latest is not None else ""

    def _final_for(self, index) -> FinalTranscript | None:
        return self._finals.get(index)


@dataclass(frozen=True)
class SessionSettings:
    source_language: str = "auto"
    target_language: str = "en-IN"
    voice_id: str | None = None
    pause_seconds: float = DEFAULT_PAUSE_SECONDS
    max_segment_seconds: float = DEFAULT_MAX_REFERENCE_SECONDS
    remove_background_noise: bool = True


@dataclass(frozen=True)
class SegmentResult:
    sequence: int
    source: str
    translation: str = ""
    error: str = ""


@dataclass(frozen=True)
class SessionUpdate:
    audio: bytes | None
    transcript: str
    translation: str
    history: list[SegmentResult]
    status: str
    queue_depth: int


@dataclass(frozen=True)
class _WorkItem:
    sequence: int
    source: str
    language: str | None
    pcm: bytes
    start_s: float | None = None
    end_s: float | None = None


class InterpreterSession:
    def __init__(
        self,
        settings: SessionSettings,
        saaras: SaarasRealtime,
        cloning: VoiceCloningClient,
        translator: GemmaTranslator,
        clock: Callable[[], float] = time.monotonic,
        keepalive_interval_seconds: float = 30.0,
        output_dir: str | Path | None = None,
        timing_log_path: str | Path | None = None,
        wall_clock: Callable[[], datetime] | None = None,
    ):
        self.settings = settings
        self.saaras = saaras
        self.cloning = cloning
        self.translator = translator
        self.clock = clock
        self.keepalive_interval_seconds = keepalive_interval_seconds
        self.output_dir = (
            Path(output_dir)
            if output_dir is not None
            else Path(__file__).resolve().parent / "outputs"
        )
        self.timing_log_path = (
            Path(timing_log_path)
            if timing_log_path is not None
            else self.output_dir / "timings.jsonl"
        )
        self.wall_clock = wall_clock or (lambda: datetime.now(IST))
        self._timings: dict[int, dict[str, tuple[float, str]]] = {}

        self.transcripts = TranscriptStore()
        self.work_queue: asyncio.Queue[_WorkItem] = asyncio.Queue()
        self.ready_audio: list[bytes] = []
        self.completed_audio: list[CompletedAudio] = []
        self.history: list[SegmentResult] = []
        self._translation_context: list[tuple[str, str]] = []
        self.background_tasks: set[asyncio.Task] = set()
        self.status = "Idle"
        self.stopped = False

        self._pcm = bytearray()
        self._vad_starts: dict[int, int] = {}
        self._pending_audio: dict[int, bytes] = {}
        self._closed_at: dict[int, float] = {}
        self._queued: set[int] = set()
        self._next_sequence = 0
        self._active_work: _WorkItem | None = None
        self._translation = ""
        self._started = False
        self._cleaned_up = False
        self._combined_wav_path: str | None = None
        self._stop_lock = asyncio.Lock()
        self._lifecycle_lock = asyncio.Lock()

    async def start(self):
        try:
            async with self._lifecycle_lock:
                if self._started and not self.stopped:
                    return
                if self._cleaned_up:
                    raise RuntimeError("A stopped interpreter session cannot be restarted")

                self.stopped = False
                self.status = "Listening"
                await self.saaras.open()
                if self.stopped:
                    return
                self._started = True
                self._spawn(self._receive_stt())
                self._spawn(self._work())
                self._spawn(self._keepalive(self.saaras, "Saaras"))
        except BaseException:
            await self.stop()
            raise

    async def handle_audio(self, sample_rate, samples) -> SessionUpdate:
        async with self._lifecycle_lock:
            if self.stopped:
                return self._update(drain_audio=False)
            if not self._started:
                raise RuntimeError("Interpreter session has not been started")

            pcm = normalize_audio(sample_rate, samples)
            if pcm:
                previous_size = len(self._pcm)
                self._pcm.extend(pcm)
                try:
                    await self.saaras.send_audio(pcm)
                except BaseException:
                    del self._pcm[previous_size:]
                    raise
                if self.stopped:
                    return self._update(drain_audio=False)

            self._enqueue_timed_out()
            return self._update()

    async def stop(self) -> str | None:
        async with self._stop_lock:
            if self._cleaned_up:
                return self._combined_wav_path
            self.stopped = True
            self._translation_context.clear()
            async with self._lifecycle_lock:
                current = asyncio.current_task()
                tasks = [task for task in self.background_tasks if task is not current]
                for task in tasks:
                    task.cancel()
                if tasks:
                    await asyncio.gather(*tasks, return_exceptions=True)
                self._translation_context.clear()
                self.background_tasks.clear()
                self._clear_work_queue()
                self._pcm.clear()
                self._vad_starts.clear()
                self._pending_audio.clear()
                self._closed_at.clear()
                self._timings.clear()
                self._queued.clear()
                self._next_sequence = 0
                self.ready_audio.clear()
                self._active_work = None
                self._started = False
                cleanup_errors = []
                try:
                    await self.saaras.close()
                except Exception as error:
                    cleanup_errors.append(str(error))
                try:
                    await self.cloning.close()
                except Exception as error:
                    cleanup_errors.append(str(error))
                try:
                    self._combined_wav_path = combine_dubbed_chunks(
                        self.completed_audio, self.output_dir
                    )
                finally:
                    self._cleaned_up = True
                if cleanup_errors:
                    self.status = "Stop cleanup failed: " + "; ".join(cleanup_errors)
            return self._combined_wav_path

    def _spawn(self, coroutine):
        task = asyncio.create_task(coroutine)
        self.background_tasks.add(task)

    async def _receive_stt(self):
        while not self.stopped:
            try:
                message = await self.saaras.recv()
            except asyncio.CancelledError:
                raise
            except Exception as error:
                self.status = (
                    INSUFFICIENT_CREDITS_MESSAGE
                    if _is_insufficient_quota_response(error)
                    else f"STT stream failed: {error}"
                )
                await self.stop()
                return

            if isinstance(message, RealtimeTranscriptPartial):
                self.transcripts.partial(
                    message.utterance_idx,
                    message.text,
                    message.language,
                )
            elif isinstance(message, RealtimeTranscriptFinal):
                self._mark_timing(message.utterance_idx, "final_transcript")
                self.transcripts.final(
                    message.utterance_idx,
                    message.text,
                    message.language,
                    start_s=message.start_s,
                    end_s=message.end_s,
                )
                self._prepare_final_audio(
                    message.utterance_idx, message.start_s, message.end_s
                )
                self._enqueue_final(message.utterance_idx)
            elif isinstance(message, RealtimeVadSpeechStart):
                if message.utterance_idx not in self._queued:
                    self._vad_starts[message.utterance_idx] = max(
                        0, self._absolute_sample() - VAD_PREFIX_PADDING_SAMPLES
                    )
            elif isinstance(message, RealtimeVadSpeechEnd):
                self._mark_timing(message.utterance_idx, "vad_end")
                self._close_vad_audio(message.utterance_idx)
            elif isinstance(message, RealtimeError):
                self.status = (
                    INSUFFICIENT_CREDITS_MESSAGE
                    if _is_insufficient_quota_response(message)
                    else f"STT error: {message.message}"
                )
                if message.is_fatal:
                    await self.stop()
                    return

    def _absolute_sample(self) -> int:
        return len(self._pcm) // 2

    def _clamp_reference(self, pcm: bytes) -> bytes:
        max_seconds = min(self.settings.max_segment_seconds, MAX_REFERENCE_SECONDS)
        maximum_bytes = int(max_seconds * SAMPLE_RATE * 2)
        return pcm[:maximum_bytes]

    def _prepare_final_audio(self, index, start_s, end_s):
        if index in self._queued or start_s is None or end_s is None:
            return
        start_sample = int(start_s * SAMPLE_RATE)
        end_sample = int(end_s * SAMPLE_RATE)
        if start_sample < 0 or end_sample <= start_sample:
            return
        pcm = bytes(self._pcm[start_sample * 2 : end_sample * 2])
        self._pending_audio[index] = self._clamp_reference(pcm)
        self._closed_at.setdefault(index, self.clock())

    def _close_vad_audio(self, index):
        if index in self._queued:
            return
        start_sample = self._vad_starts.pop(index, None)
        if start_sample is None:
            return
        absolute_sample = self._absolute_sample()
        end_silence_samples = int(self.settings.pause_seconds * SAMPLE_RATE)
        end_sample = max(start_sample, absolute_sample - end_silence_samples)
        if end_sample == start_sample and absolute_sample > start_sample:
            end_sample = absolute_sample
        transcript = self.transcripts._final_for(index)
        if (
            transcript is not None
            and transcript.start_s is not None
            and transcript.end_s is not None
        ):
            self._closed_at.setdefault(index, self.clock())
            self._enqueue_final(index)
            return
        pcm = bytes(self._pcm[start_sample * 2 : end_sample * 2])
        self._pending_audio[index] = self._clamp_reference(pcm)
        self._closed_at[index] = self.clock()
        if self.transcripts._final_for(index) is None:
            self.status = f"Transcribing segment {index}"
        self._enqueue_final(index)

    def _enqueue_final(self, index):
        if index not in self._queued:
            self._flush_ready_work()

    def _enqueue_timed_out(self):
        self._flush_ready_work(now=self.clock())

    def _flush_ready_work(self, now=None):
        while self._next_sequence in self._pending_audio:
            index = self._next_sequence
            transcript = self.transcripts._final_for(index)
            if (
                transcript is None
                and now is not None
                and now - self._closed_at[index] >= FINAL_TIMEOUT_SECONDS
            ):
                transcript = self.transcripts.fallback(index)
                if transcript is not None:
                    logger.warning(
                        "Saaras finalization timeout for utterance %d; using latest partial",
                        index,
                    )
            if transcript is None:
                return
            self._enqueue(index, transcript)

    def _enqueue(self, index, transcript):
        pcm = self._pending_audio.pop(index)
        self._closed_at.pop(index, None)
        self._queued.add(index)
        self._next_sequence += 1
        self.work_queue.put_nowait(
            _WorkItem(
                sequence=index,
                source=transcript.text,
                language=transcript.language,
                pcm=pcm,
                start_s=transcript.start_s,
                end_s=transcript.end_s,
            )
        )

    def _mark_timing(self, sequence: int, event: str) -> None:
        events = self._timings.setdefault(sequence, {})
        if event not in events:
            events[event] = (
                self.clock(),
                self.wall_clock().isoformat(timespec="milliseconds"),
            )

    def _write_timing(self, sequence: int) -> None:
        events = self._timings.pop(sequence, {})
        if any(event not in events for event in TIMING_EVENTS):
            return
        monotonic_times = [events[event][0] for event in TIMING_EVENTS]
        if any(
            later < earlier
            for earlier, later in zip(monotonic_times, monotonic_times[1:])
        ):
            return

        def elapsed_ms(start: str, end: str) -> float:
            return round((events[end][0] - events[start][0]) * 1000, 3)

        record = {
            "sequence": sequence,
            **{f"{event}_at": events[event][1] for event in TIMING_EVENTS},
            "saaras_finalize_ms": elapsed_ms("vad_end", "final_transcript"),
            "pipeline_trigger_ms": elapsed_ms("vad_end", "translation_start"),
            "translation_ms": elapsed_ms("translation_start", "translation_end"),
            "tts_ms": elapsed_ms("tts_start", "tts_end"),
        }
        try:
            self.timing_log_path.parent.mkdir(parents=True, exist_ok=True)
            with self.timing_log_path.open("a", encoding="utf-8") as log:
                log.write(json.dumps(record, separators=(",", ":")) + "\n")
        except OSError as error:
            logger.warning("Could not write segment timing log: %s", error)

    async def _work(self):
        while True:
            item = await self.work_queue.get()
            self._active_work = item
            translation = ""
            try:
                self.status = f"Translating segment {item.sequence}"
                self._mark_timing(item.sequence, "translation_start")
                translation = await self.translator.translate(
                    item.source,
                    item.language or self.settings.source_language,
                    self.settings.target_language,
                    context=list(self._translation_context),
                )
                self._mark_timing(item.sequence, "translation_end")
                reference_wav = (
                    pcm_to_wav(item.pcm)
                    if self.settings.voice_id is None
                    else None
                )
                self.status = f"Synthesizing segment {item.sequence}"
                self._mark_timing(item.sequence, "tts_start")
                audio = await self.cloning.synthesize(
                    translation, reference_wav=reference_wav
                )
                self._mark_timing(item.sequence, "tts_end")
            except asyncio.CancelledError:
                self._timings.pop(item.sequence, None)
                raise
            except Exception as error:
                self._timings.pop(item.sequence, None)
                failure_message = (
                    INSUFFICIENT_CREDITS_MESSAGE
                    if _is_insufficient_quota_response(error)
                    else str(error)
                )
                self.history.append(
                    SegmentResult(
                        sequence=item.sequence,
                        source=item.source,
                        translation=translation,
                        error=failure_message,
                    )
                )
                self.status = (
                    failure_message
                    if _is_insufficient_quota_response(error)
                    else f"Segment {item.sequence} failed: {failure_message}"
                )
            else:
                self.history.append(
                    SegmentResult(
                        sequence=item.sequence,
                        source=item.source,
                        translation=translation,
                    )
                )
                self._translation = translation
                self._translation_context.append((item.source, translation))
                self._translation_context = self._translation_context[-3:]
                self.completed_audio.append(
                    CompletedAudio(
                        sequence=item.sequence,
                        start_s=item.start_s,
                        end_s=item.end_s,
                        mp3=audio,
                    )
                )
                self._write_timing(item.sequence)
                self.ready_audio.append(audio)
                self.status = f"Segment {item.sequence} ready"
            finally:
                self._active_work = None
                self.work_queue.task_done()

    async def _keepalive(self, adapter, name):
        while True:
            await asyncio.sleep(self.keepalive_interval_seconds)
            try:
                await adapter.ping()
            except asyncio.CancelledError:
                raise
            except Exception as error:
                logger.warning("%s keepalive failed: %s", name, error)

    def _update(self, drain_audio=True) -> SessionUpdate:
        audio = None
        if drain_audio and self.ready_audio:
            audio = self.ready_audio.pop(0)
        queue_depth = self.work_queue.qsize() + len(self._pending_audio)
        if self._active_work is not None:
            queue_depth += 1
        return SessionUpdate(
            audio=audio,
            transcript=self.transcripts.latest_text(),
            translation=self._translation,
            history=list(self.history),
            status=self.status,
            queue_depth=queue_depth,
        )

    def _clear_work_queue(self):
        while True:
            try:
                self.work_queue.get_nowait()
            except asyncio.QueueEmpty:
                return
            self.work_queue.task_done()
