"""The same agent as agent.py, with per-turn timing and the latency settings from the post.

Compared with agent.py:
- It prints LiveKit's timing metrics for every turn (Appendix A).
- It lowers LiveKit's endpointing delay to 0.2 s (Appendix B, change 1).
- It shortens Sarvam's silence window to 300 ms (Appendix B, change 2).

A shorter silence window answers sooner but cuts off callers who pause mid-sentence more often.
Change these values one at a time, and measure both reply time and cut-offs after each change.
"""
import json

from dotenv import load_dotenv
from livekit import agents
from livekit.agents import AgentServer, AgentSession
from livekit.plugins import sarvam

from agent import MOCK_BORROWER, EmiAgent

load_dotenv()

ENDPOINTING_MIN_DELAY_S = 0.2  # LiveKit's default is 0.5. Lower in steps, then measure.
SILENCE_WINDOW_MS = 300  # Sarvam's default on saaras:v4 is 1000. Try 700, then 500, then 300.

server = AgentServer()


@server.rtc_session()
async def entrypoint(ctx: agents.JobContext):
    borrower = json.loads(ctx.job.metadata) if ctx.job.metadata else MOCK_BORROWER

    tts = sarvam.TTS(
        target_language_code="hi-IN",
        model="bulbul:v4-flash",
        speaker="shubh_enhi_banking",
        speech_sample_rate=16000,
        output_audio_codec="linear16",
    )
    tts.prewarm()

    session = AgentSession(
        stt=sarvam.STTRealtime(
            model="saaras:v4",
            language="hi-IN",
            stream_type="fast",
            mode="codemix",
            vad_min_silence_ms=SILENCE_WINDOW_MS,
        ),
        llm=sarvam.LLM(model="sarvam-105b-conversations"),
        tts=tts,
        vad=None,
        turn_handling={
            "turn_detection": "stt",
            "endpointing": {"min_delay": ENDPOINTING_MIN_DELAY_S},
        },
    )

    @session.on("conversation_item_added")
    def on_item(ev):
        item = ev.item
        m = getattr(item, "metrics", None) or {}
        if item.role == "assistant" and m.get("e2e_latency") is not None:
            print(
                f"e2e={m['e2e_latency']:.2f}s "
                f"llm_ttft={m.get('llm_node_ttft')} "
                f"tts_ttfb={m.get('tts_node_ttfb')}"
            )
        elif item.role == "user":
            print(
                f"end_of_turn_delay={m.get('end_of_turn_delay')} "
                f"transcription_delay={m.get('transcription_delay')}"
            )

    await session.start(agent=EmiAgent(borrower), room=ctx.room)


if __name__ == "__main__":
    agents.cli.run_app(server)
