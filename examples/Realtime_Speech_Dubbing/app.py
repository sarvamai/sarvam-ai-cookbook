import asyncio
import json
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import gradio as gr
import numpy as np
from sarvamai import AsyncSarvamAI

from config import (
    DEFAULT_MAX_REFERENCE_SECONDS,
    DEFAULT_PAUSE_SECONDS,
    MAX_REFERENCE_SECONDS,
    SAMPLE_RATE,
    SOURCE_LANGUAGES,
    TARGET_LANGUAGES,
    get_api_key,
)
from interpreter import InterpreterSession, SessionSettings, SessionUpdate
from playback import PlaybackQueue
from sarvam_streams import SaarasRealtime, VoiceCloningClient
from translation import GemmaTranslator

OUTPUT_DIR = Path(__file__).resolve().parent / "outputs"
NONE_VOICE_VALUE = ""
NONE_VOICE_CHOICE = ("None", NONE_VOICE_VALUE)
VOICE_LIST_PAGE_SIZE = 200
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


def saved_voice_id_or_none(value) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def saved_voice_choices(voices) -> list[tuple[str, str]]:
    choices = [NONE_VOICE_CHOICE]
    used_labels: set[str] = set()
    for voice in voices:
        if getattr(voice, "status", "active") != "active":
            continue
        voice_id = getattr(voice, "id", None)
        if not voice_id:
            continue
        name = (getattr(voice, "name", None) or "Untitled").strip() or "Untitled"
        language = (getattr(voice, "language", None) or "").strip()
        label = f"{name} ({language})" if language else name
        if label in used_labels:
            label = f"{label} ({voice_id})"
        used_labels.add(label)
        choices.append((label, voice_id))
    return choices


async def list_saved_voices(client):
    voices = []
    seen: set[str] = set()
    offset = 0
    while offset < VOICE_LIST_PAGE_SIZE * 10:
        response = await client.voice_cloning.list_voices(
            limit=VOICE_LIST_PAGE_SIZE,
            offset=offset,
        )
        page = list(response.data.voices)
        fresh = [voice for voice in page if voice.id not in seen]
        if not fresh:
            break
        seen.update(voice.id for voice in fresh)
        voices.extend(fresh)
        if len(page) < VOICE_LIST_PAGE_SIZE:
            break
        offset += len(page)
    return voices


async def load_saved_voices():
    try:
        client = AsyncSarvamAI(api_subscription_key=get_api_key())
        choices = saved_voice_choices(await list_saved_voices(client))
    except Exception as error:
        if _is_insufficient_quota_response(error):
            gr.Warning(INSUFFICIENT_CREDITS_MESSAGE)
        choices = [NONE_VOICE_CHOICE]
    return gr.Dropdown(choices=choices, value=NONE_VOICE_VALUE)


class _SessionLifecycle:
    def __init__(self):
        self.active: InterpreterSession | None = None
        self.pending: InterpreterSession | None = None
        self.playback: PlaybackQueue | None = None
        self.cancelled = False
        self.lock: asyncio.Lock | None = None


def _coerce_lifecycle(value):
    if isinstance(value, _SessionLifecycle):
        return value
    lifecycle = _SessionLifecycle()
    lifecycle.active = value
    return lifecycle


def build_session(settings: SessionSettings) -> InterpreterSession:
    client = AsyncSarvamAI(api_subscription_key=get_api_key())
    return InterpreterSession(
        settings=settings,
        saaras=SaarasRealtime(
            client,
            settings.source_language,
            pause_seconds=settings.pause_seconds,
        ),
        cloning=VoiceCloningClient(
            client,
            settings.target_language,
            voice_id=settings.voice_id,
            remove_background_noise=settings.remove_background_noise,
        ),
        translator=GemmaTranslator(client),
    )


def stage_label(update: SessionUpdate) -> str:
    status = update.status
    normalized = status.lower()
    if "error" in normalized or "fail" in normalized:
        return status
    if update.audio is not None:
        return "Playing"
    if "synth" in normalized or "clon" in normalized:
        return "Synthesizing"
    if "translat" in normalized:
        return "Translating"
    if "transcrib" in normalized or "stt" in normalized:
        return "Transcribing"
    if "listen" in normalized or "ready" in normalized:
        return "Listening"
    return status


def create_app(
    session_factory: Callable[[SessionSettings], InterpreterSession] | None = None,
) -> gr.Blocks:
    factory = session_factory or build_session

    with gr.Blocks(title="Realtime Speech Dubbing") as demo:
        gr.Markdown(
            "# Realtime Speech Dubbing\n"
            "Speak into the microphone. Complete translated audio segments play "
            "in capture order after each pause."
        )
        gr.Markdown(
            "Use headphones and enable browser echo cancellation so dubbed "
            "playback is not captured by the microphone."
        )

        with gr.Row():
            source_language = gr.Dropdown(
                choices=[(name, code) for code, name in SOURCE_LANGUAGES.items()],
                value="auto",
                label="Source language",
            )
            target_language = gr.Dropdown(
                choices=[(name, code) for code, name in TARGET_LANGUAGES.items()],
                value="en-IN",
                label="Target language",
            )
        with gr.Accordion("Advanced options", open=False):
            voice_id = gr.Dropdown(
                choices=[NONE_VOICE_CHOICE],
                value=NONE_VOICE_VALUE,
                label="Saved voice ID (optional)",
                info="Leave blank to use each segment as its own voice reference",
            )
            with gr.Row():
                pause_duration = gr.Number(
                    value=DEFAULT_PAUSE_SECONDS,
                    label="Pause duration",
                    minimum=0.0,
                    step=0.1,
                )
                max_chunk_duration = gr.Number(
                    value=DEFAULT_MAX_REFERENCE_SECONDS,
                    label="Max chunk duration",
                    minimum=0.25,
                    maximum=MAX_REFERENCE_SECONDS,
                    step=0.5,
                )
            remove_background_noise = gr.Checkbox(
                value=True,
                label="Remove background noise",
            )
            gr.Markdown(
                "Switching off can slightly lower latency at the cost of reference quality.",
                elem_classes=["advanced-options-note"],
            )
        with gr.Row():
            microphone = gr.Audio(
                sources=["microphone"],
                type="numpy",
                streaming=True,
                recording=False,
                label="Microphone",
            )
            dubbed_audio = gr.Audio(
                streaming=False,
                autoplay=True,
                interactive=False,
                type="filepath",
                format="mp3",
                label="Dubbed audio",
            )
        combined_audio = gr.Audio(
            streaming=False,
            autoplay=False,
            interactive=False,
            type="filepath",
            label="Combined WAV",
        )

        gr.HTML(
            """
<style>
.advanced-options-note {
    font-size: 0.85rem;
}
#stage-indicator textarea {
    animation: stage-pulse 1.8s ease-in-out infinite;
}
@keyframes stage-pulse {
    0%, 100% { opacity: 1; }
    50% { opacity: 0.65; }
}
@media (prefers-reduced-motion: reduce) {
    #stage-indicator textarea { animation: none; }
}
</style>
"""
        )
        stage = gr.Textbox(
            value="Idle",
            label="Stage",
            interactive=False,
            elem_id="stage-indicator",
        )
        with gr.Row():
            transcript = gr.Textbox(
                value="",
                label="Current transcript",
                interactive=False,
            )
            translation = gr.Textbox(
                value="",
                label="Translation",
                interactive=False,
            )
        history = gr.Dataframe(
            headers=["Segment", "Source", "Translation", "Error"],
            value=[],
            label="Segment history",
            interactive=False,
        )
        queue_depth = gr.Number(
            value=0,
            precision=0,
            label="Queue depth",
            interactive=False,
        )
        session_state = gr.State(_SessionLifecycle())

        def update_max_chunk_visibility(saved_voice_id):
            return gr.Number(visible=saved_voice_id_or_none(saved_voice_id) is None)

        voice_id.change(
            update_max_chunk_visibility,
            inputs=[voice_id],
            outputs=[max_chunk_duration],
        )

        def lifecycle_result(
            lifecycle, interactive, stage_value, combined_path=None, max_chunk_visible=True
        ):
            return (
                lifecycle,
                gr.Dropdown(interactive=interactive),
                gr.Dropdown(interactive=interactive),
                gr.Dropdown(interactive=interactive),
                gr.Number(interactive=interactive),
                gr.Number(interactive=interactive, visible=max_chunk_visible),
                stage_value,
                combined_path,
                gr.Checkbox(interactive=interactive),
            )

        async def start_session(
            source,
            target,
            saved_voice_id,
            pause_duration_seconds,
            max_chunk_duration_seconds,
            current_lifecycle,
            remove_background_noise_enabled=True,
        ):
            lifecycle = _coerce_lifecycle(current_lifecycle)
            if lifecycle.lock is None:
                lifecycle.lock = asyncio.Lock()

            async with lifecycle.lock:
                if lifecycle.active is not None:
                    await lifecycle.active.stop()
                    lifecycle.active = None
                if lifecycle.playback is not None:
                    lifecycle.playback.clear()
                    lifecycle.playback = None

                session = None
                try:
                    selected_voice = saved_voice_id_or_none(saved_voice_id)
                    settings = SessionSettings(
                        source_language=source,
                        target_language=target,
                        voice_id=selected_voice,
                        pause_seconds=float(pause_duration_seconds),
                        max_segment_seconds=float(max_chunk_duration_seconds),
                        remove_background_noise=remove_background_noise_enabled,
                    )
                    session = factory(settings)
                    lifecycle.pending = session
                    lifecycle.cancelled = False
                except Exception as error:
                    if session is not None:
                        await session.stop()
                    lifecycle.pending = None
                    message = (
                        INSUFFICIENT_CREDITS_MESSAGE
                        if _is_insufficient_quota_response(error)
                        else f"Start failed: {error}"
                    )
                    return lifecycle_result(lifecycle, True, message)

            try:
                await session.start()
            except Exception as error:
                async with lifecycle.lock:
                    is_current = lifecycle.pending is session
                    cancelled = is_current and lifecycle.cancelled
                    if is_current:
                        lifecycle.pending = None
                    if lifecycle.active is session:
                        lifecycle.active = None
                    await session.stop()
                    if lifecycle.active is not None or lifecycle.pending is not None:
                        return lifecycle_result(lifecycle, False, "Listening")
                    stage_value = "Stopped" if cancelled else (
                        INSUFFICIENT_CREDITS_MESSAGE
                        if _is_insufficient_quota_response(error)
                        else f"Start failed: {error}"
                    )
                    return lifecycle_result(lifecycle, True, stage_value)

            async with lifecycle.lock:
                if lifecycle.pending is not session or lifecycle.cancelled:
                    if lifecycle.pending is session:
                        lifecycle.pending = None
                    if lifecycle.active is session:
                        lifecycle.active = None
                    await session.stop()
                    if lifecycle.active is not None or lifecycle.pending is not None:
                        return lifecycle_result(lifecycle, False, "Listening")
                    return lifecycle_result(lifecycle, True, "Stopped")

                lifecycle.pending = None
                lifecycle.active = session
                lifecycle.playback = PlaybackQueue(OUTPUT_DIR)
                return lifecycle_result(
                    lifecycle,
                    False,
                    "Listening",
                    max_chunk_visible=selected_voice is None,
                )

        async def stream_audio(audio, session):
            lifecycle = _coerce_lifecycle(session)
            session = lifecycle.active
            if session is None:
                yield gr.skip(), "", "", [], 0, "Stopped"
                return
            playback = lifecycle.playback
            if playback is None:
                playback = PlaybackQueue(OUTPUT_DIR)
                lifecycle.playback = playback

            if audio is None:
                sample_rate = SAMPLE_RATE
                samples = np.array([], dtype=np.int16)
            else:
                sample_rate, samples = audio

            try:
                update = await session.handle_audio(sample_rate, samples)
            except Exception as error:
                message = (
                    INSUFFICIENT_CREDITS_MESSAGE
                    if _is_insufficient_quota_response(error)
                    else f"Audio error: {error}"
                )
                yield gr.skip(), "", "", [], 0, message
                return

            rows = [
                [item.sequence, item.source, item.translation, item.error]
                for item in update.history
            ]
            try:
                if update.audio is not None:
                    playback.enqueue(update.audio)
            except Exception as error:
                yield (
                    gr.skip(),
                    update.transcript,
                    update.translation,
                    rows,
                    update.queue_depth,
                    f"Audio error: {error}",
                )
                return
            released_path = playback.poll()
            yield (
                released_path if released_path is not None else gr.skip(),
                update.transcript,
                update.translation,
                rows,
                update.queue_depth,
                stage_label(replace(update, audio=released_path)),
            )

        async def stop_session(current_lifecycle):
            lifecycle = _coerce_lifecycle(current_lifecycle)
            if lifecycle.lock is None:
                lifecycle.lock = asyncio.Lock()
            stage_value = "Stopped"
            combined_path = None
            async with lifecycle.lock:
                target = lifecycle.pending or lifecycle.active
                if lifecycle.pending is not None:
                    lifecycle.cancelled = True
                lifecycle.active = None
                if lifecycle.playback is not None:
                    lifecycle.playback.clear()
                    lifecycle.playback = None
                if target is not None:
                    try:
                        combined_path = await target.stop()
                        cleanup_status = getattr(target, "status", "")
                        if cleanup_status.startswith("Stop cleanup failed:"):
                            stage_value = cleanup_status
                    except Exception as error:
                        combined_path = getattr(target, "_combined_wav_path", None)
                        stage_value = f"Stop failed: {error}"
            return lifecycle_result(lifecycle, True, stage_value, combined_path)

        def playback_started(audio_path, current_lifecycle):
            lifecycle = _coerce_lifecycle(current_lifecycle)
            if lifecycle.playback is not None:
                lifecycle.playback.mark_playing(audio_path)

        lifecycle_outputs = [
            session_state,
            source_language,
            target_language,
            voice_id,
            pause_duration,
            max_chunk_duration,
            stage,
            combined_audio,
            remove_background_noise,
        ]
        demo.load(load_saved_voices, outputs=[voice_id])
        microphone.start_recording(
            start_session,
            inputs=[
                source_language,
                target_language,
                voice_id,
                pause_duration,
                max_chunk_duration,
                session_state,
                remove_background_noise,
            ],
            outputs=lifecycle_outputs,
        )
        microphone.stream(
            stream_audio,
            inputs=[microphone, session_state],
            outputs=[
                dubbed_audio,
                transcript,
                translation,
                history,
                queue_depth,
                stage,
            ],
            stream_every=0.25,
            time_limit=None,
        )
        dubbed_audio.play(
            playback_started,
            inputs=[dubbed_audio, session_state],
            outputs=[],
        )
        microphone.stop_recording(
            stop_session,
            inputs=[session_state],
            outputs=lifecycle_outputs,
        )

    demo.queue()
    return demo


def main() -> None:
    create_app().launch(share=True)


if __name__ == "__main__":
    main()
