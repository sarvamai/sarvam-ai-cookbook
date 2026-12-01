import asyncio
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import gradio as gr
import numpy as np
from sarvamai import AsyncSarvamAI

from config import SAMPLE_RATE, SOURCE_LANGUAGES, TARGET_LANGUAGES, get_api_key
from interpreter import InterpreterSession, SessionSettings, SessionUpdate
from playback import PlaybackQueue
from sarvam_streams import SaarasRealtime, VoiceCloningClient
from translation import GemmaTranslator

OUTPUT_DIR = Path(__file__).resolve().parent / "outputs"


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
        saaras=SaarasRealtime(client, settings.source_language),
        cloning=VoiceCloningClient(
            client,
            settings.target_language,
            voice_id=settings.voice_id,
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
        voice_id = gr.Textbox(
            value="",
            label="Saved voice ID (optional)",
            placeholder="Leave blank to use each segment as its own voice reference",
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

        def lifecycle_result(
            lifecycle, interactive, stage_value, combined_path=None
        ):
            return (
                lifecycle,
                gr.Dropdown(interactive=interactive),
                gr.Dropdown(interactive=interactive),
                gr.Textbox(interactive=interactive),
                stage_value,
                combined_path,
            )

        async def start_session(
            source,
            target,
            saved_voice_id,
            current_lifecycle,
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
                    settings = SessionSettings(
                        source_language=source,
                        target_language=target,
                        voice_id=saved_voice_id.strip() or None,
                    )
                    session = factory(settings)
                    lifecycle.pending = session
                    lifecycle.cancelled = False
                except Exception as error:
                    if session is not None:
                        await session.stop()
                    lifecycle.pending = None
                    return lifecycle_result(
                        lifecycle, True, f"Start failed: {error}"
                    )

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
                    stage_value = (
                        "Stopped" if cancelled else f"Start failed: {error}"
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
                return lifecycle_result(lifecycle, False, "Listening")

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
                yield gr.skip(), "", "", [], 0, f"Audio error: {error}"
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
            stage,
            combined_audio,
        ]
        microphone.start_recording(
            start_session,
            inputs=[
                source_language,
                target_language,
                voice_id,
                session_state,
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
