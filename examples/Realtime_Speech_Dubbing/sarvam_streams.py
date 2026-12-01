import base64
import io
import wave
from contextlib import AsyncExitStack
from typing import Any

from sarvamai import (
    AsyncSarvamAI,
    RealtimeAudioInput,
    RealtimeEnd,
    RealtimePing,
)

from audio import validate_reference_pcm
from config import SAMPLE_RATE, to_saaras_language


class SaarasRealtime:
    def __init__(self, client: AsyncSarvamAI, source_language: str):
        self._client = client
        self._source_language = source_language
        self._socket: Any | None = None
        self._exit_stack: AsyncExitStack | None = None

    async def open(self) -> None:
        self._exit_stack = AsyncExitStack()
        try:
            self._socket = await self._exit_stack.enter_async_context(
                self._client.speech_to_text_realtime_streaming.connect(
                    language_code=to_saaras_language(self._source_language),
                    model="saaras:v4",
                    endpointing="vad",
                    return_timestamps="true",
                    encoding="linear16",
                    sample_rate="16000",
                )
            )
        except BaseException:
            await self._exit_stack.aclose()
            self._exit_stack = None
            raise

    async def send_audio(self, pcm: bytes) -> None:
        await self._socket.send_realtime_audio_input(
            RealtimeAudioInput(audio=base64.b64encode(pcm).decode("ascii"))
        )

    async def recv(self) -> Any:
        return await self._socket.recv()

    async def ping(self) -> None:
        await self._socket.send_realtime_ping(RealtimePing())

    async def close(self) -> None:
        try:
            if self._socket is not None:
                await self._socket.send_realtime_end(RealtimeEnd())
        finally:
            if self._exit_stack is not None:
                await self._exit_stack.aclose()
            self._socket = None
            self._exit_stack = None


class VoiceCloningClient:
    def __init__(
        self,
        client: AsyncSarvamAI,
        target_language: str,
        voice_id: str | None = None,
    ):
        self._client = client
        self._target_language = target_language
        self.voice_id = voice_id

    async def synthesize(
        self, text: str, reference_wav: bytes | None = None
    ) -> bytes:
        if (self.voice_id is None) == (reference_wav is None):
            raise ValueError("Provide exactly one of saved voice_id or reference_wav")

        kwargs: dict[str, Any] = {
            "text": text,
            "language_code": self._target_language,
            "output_audio_codec": "mp3",
            "enable_vad": True,
            "remove_background_noise": True,
        }
        if self.voice_id is not None:
            kwargs["voice_id"] = self.voice_id
        else:
            assert reference_wav is not None
            reference_seconds = self._reference_seconds(reference_wav)
            kwargs.update(
                ref_audio=reference_wav,
                ref_audio_duration=reference_seconds,
                max_audio_duration=reference_seconds,
            )

        response = await self._client.voice_cloning.convert(**kwargs)
        return base64.b64decode(response.audio_b64)

    @staticmethod
    def _reference_seconds(reference_wav: bytes) -> float:
        try:
            with wave.open(io.BytesIO(reference_wav), "rb") as audio:
                if (
                    audio.getnchannels() != 1
                    or audio.getsampwidth() != 2
                    or audio.getframerate() != SAMPLE_RATE
                ):
                    raise ValueError(
                        "Reference WAV must be mono 16-bit PCM at 16 kHz"
                    )
                pcm = audio.readframes(audio.getnframes())
        except (wave.Error, EOFError) as error:
            raise ValueError("Reference audio is not a valid WAV") from error
        return validate_reference_pcm(pcm)

    async def close(self) -> None:
        return None
