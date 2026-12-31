"""End-to-end reply time of the blog's own agent, as a caller would hear it.

It runs this repo's EmiAgent (agent.py) unchanged: its instructions, its record_promise_to_pay tool
and its fixed opener. The caller is reactive. It waits
for the opener, then says each scripted line 0.8 s after the agent goes quiet, the way a person would.

Reply time = the caller's last voiced sample -> the agent's first audio frame at a real-time sink.
Line ends come from the corpus json (Bulbul's trailing silence trimmed); make_corpus.py builds it.
Input frames are delivered when their 10 ms has elapsed, as from a microphone, never early.

    python bench/make_corpus.py                      # once: caller recordings in bench/callers/
    python bench/blog_e2e.py --config tuned --caller syn/A_cooperative__shreya_hi_conversational
    python bench/blog_e2e_summary.py bench/results/<date>/blog_e2e.jsonl

Each take appends one row to bench/results/<date>/blog_e2e.jsonl.
"""
import argparse
import asyncio
import datetime as dt
import importlib.metadata as md
import importlib.util
import json
import platform
import sys
import time
import wave
from pathlib import Path

import numpy as np

BENCH = Path(__file__).resolve().parent
BLOG_REPO = BENCH.parent

from dotenv import load_dotenv  # noqa: E402

load_dotenv(BLOG_REPO / ".env")
from livekit import rtc  # noqa: E402
from livekit.agents import AgentSession, llm, stt  # noqa: E402
from livekit.agents.llm import ChatMessage  # noqa: E402
from livekit.agents.utils import http_context  # noqa: E402
from livekit.agents.voice import io  # noqa: E402
from livekit.plugins import sarvam  # noqa: E402

# Load the blog's agent.py by path, so its EmiAgent is used exactly as published.
_spec = importlib.util.spec_from_file_location("blog_agent", BLOG_REPO / "agent.py")
blog = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(blog)

SR_TTS = 16000
FRAME_S = 0.01
THINK_S = 0.8      # caller's pause after the agent stops talking, before the next line
QUIET_S = 1.2      # the agent counts as done after this long with no audio and not thinking/speaking
NO_REPLY_S = 12.0  # give up waiting for a reply after this

# Session settings. "blog" is agent.py as published; "tuned" is agent_tuned.py.
CONFIGS = {
    "blog": dict(stream_type="fast", silence=None, min_delay=None),
    "tuned": dict(stream_type="fast", silence=300, min_delay=0.2),
    # plugin defaults for stream type and endpointing (Table 2's "defaults" row)
    "defaults_balanced": dict(stream_type="balanced", silence=None, min_delay=None),
}


class ReactiveInput(io.AudioInput):
    """Real-time 10 ms frames: silence unless a caller line is queued. Records the wall time of each
    line's last sample, i.e. when that sample would have been spoken."""

    def __init__(self, sr: int) -> None:
        super().__init__(label="caller")
        self.sr, self.n = sr, int(sr * FRAME_S)
        self.t0: float | None = None
        self.i = 0  # frames delivered
        self._buf = np.zeros(0, np.int16)
        self._pending_end: list[tuple[int, asyncio.Future]] = []  # (sample index of line end, future)
        self._pos = 0  # samples delivered
        self._closed = False

    def say(self, pcm: np.ndarray) -> asyncio.Future:
        """Queue a line; the future resolves to the wall time of its last sample."""
        start = self._pos + len(self._buf)
        self._buf = np.concatenate([self._buf, pcm])
        fut = asyncio.get_running_loop().create_future()
        self._pending_end.append((start + len(pcm), fut))
        return fut

    def close(self) -> None:
        self._closed = True

    async def __anext__(self) -> rtc.AudioFrame:
        if self._closed:
            raise StopAsyncIteration
        if self.t0 is None:
            self.t0 = time.time()
        # a frame is available once its 10 ms has been captured
        delay = self.t0 + (self.i + 1) * FRAME_S - time.time()
        if delay > 0:
            await asyncio.sleep(delay)
        if len(self._buf) >= self.n:
            chunk, self._buf = self._buf[: self.n], self._buf[self.n:]
        else:
            chunk = np.concatenate([self._buf, np.zeros(self.n - len(self._buf), np.int16)])
            self._buf = np.zeros(0, np.int16)
        self.i += 1
        self._pos += self.n
        for end, fut in list(self._pending_end):
            if self._pos >= end and not fut.done():
                fut.set_result(self.t0 + end / self.sr)  # when that last sample was spoken
                self._pending_end.remove((end, fut))
        return rtc.AudioFrame(chunk.tobytes(), self.sr, 1, self.n)


class RealtimeSink(io.AudioOutput):
    """Plays frames at real-time pace (to nowhere) and records when each reply starts sounding."""

    def __init__(self) -> None:
        super().__init__(label="sink", capabilities=io.AudioOutputCapabilities(pause=False))
        self.q: asyncio.Queue = asyncio.Queue()
        self.starts: list[float] = []
        self.last_audio = 0.0
        self.active = False
        self._task = None
        self._pos = 0.0

    async def capture_frame(self, frame) -> None:
        await super().capture_frame(frame)
        if self._task is None:
            self._task = asyncio.create_task(self._play())
        self.q.put_nowait(frame)

    def flush(self) -> None:
        super().flush()
        self.q.put_nowait("end")

    def clear_buffer(self) -> None:
        while not self.q.empty():
            self.q.get_nowait()
        self.q.put_nowait("clear")

    async def _play(self) -> None:
        while True:
            f = await self.q.get()
            if isinstance(f, str):
                if self.active:
                    self.active = False
                    self.on_playback_finished(playback_position=self._pos, interrupted=(f == "clear"))
                elif f == "clear":
                    self.on_playback_finished(playback_position=0.0, interrupted=True)
                self.last_audio = time.time()
                continue
            if not self.active:
                self.active, self._pos = True, 0.0
                t = time.time()
                self.starts.append(t)
                self.on_playback_started(created_at=t)
            await asyncio.sleep(f.duration)
            self._pos += f.duration
            self.last_audio = time.time()


class IdSTT(sarvam.STTRealtime):
    """STTRealtime that keeps its streams, to read Sarvam's request and session ids afterwards."""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.opened: list = []

    def stream(self, **kwargs):
        s = super().stream(**kwargs)
        self.opened.append((time.time(), s))
        return s


class IdTTS(sarvam.TTS):
    """sarvam.TTS that keeps each synthesis stream, to read its client and server request ids."""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.opened: list = []

    def stream(self, **kwargs):
        s = super().stream(**kwargs)
        self.opened.append((time.time(), s))
        return s


class TeedAgent(blog.EmiAgent):
    """The blog's EmiAgent, unchanged, plus recorders of STT events and LLM completion ids."""

    events: list = []
    llm_calls: list = []

    async def stt_node(self, audio, model_settings):
        async for ev in blog.EmiAgent.default.stt_node(self, audio, model_settings):
            if isinstance(ev, stt.SpeechEvent):
                alt = ev.alternatives[0] if ev.alternatives else None
                TeedAgent.events.append({"wall": time.time(), "type": ev.type.value,
                                         "text": alt.text if alt else None})
            yield ev

    async def llm_node(self, chat_ctx, tools, model_settings):
        # One row per LLM request: when it started, Sarvam's completion id, first-chunk time.
        call = {"wall": time.time(), "id": None, "first_chunk": None}
        TeedAgent.llm_calls.append(call)
        async for chunk in blog.EmiAgent.default.llm_node(self, chat_ctx, tools, model_settings):
            if isinstance(chunk, llm.ChatChunk) and call["id"] is None:
                call["id"], call["first_chunk"] = chunk.id, time.time()
            yield chunk


async def wait_agent_done(session_state: dict, sink: RealtimeSink, since: float, timeout: float) -> bool:
    """True once the agent has spoken after `since` and then been quiet for QUIET_S."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        spoke = any(s > since for s in sink.starts)
        busy = sink.active or session_state["agent"] in ("thinking", "speaking")
        if spoke and not busy and time.time() - sink.last_audio > QUIET_S:
            return True
        await asyncio.sleep(0.05)
    return False


async def watch_loop_lag(stats: dict) -> None:
    while True:
        t = time.perf_counter()
        await asyncio.sleep(0.05)
        stats["max_loop_lag_ms"] = max(stats["max_loop_lag_ms"], (time.perf_counter() - t - 0.05) * 1000)


async def main(a) -> dict:
    http_context._new_session_ctx()
    caller = BENCH / "callers" / a.caller
    meta = json.loads(caller.with_suffix(".json").read_text(encoding="utf-8"))
    with wave.open(str(caller.with_suffix(".wav"))) as w:
        sr = w.getframerate()
        pcm = np.frombuffer(w.readframes(w.getnframes()), np.int16)
    lines = [(s["text"], pcm[int(s["start"] * sr):int(s["end"] * sr)]) for s in meta["segments"]]
    if a.max_lines:
        lines = lines[: a.max_lines]

    cfg = CONFIGS[a.config]
    tts = IdTTS(target_language_code="hi-IN", model="bulbul:v4-flash", speaker="shubh_enhi_banking",
                     speech_sample_rate=SR_TTS, output_audio_codec="linear16")
    tts.prewarm()
    stt_kwargs = dict(model="saaras:v4", language="hi-IN", stream_type=cfg["stream_type"], mode="codemix")
    if cfg["silence"] is not None:
        stt_kwargs["vad_min_silence_ms"] = cfg["silence"]
    turn_handling = {"turn_detection": "stt"}
    if cfg["min_delay"] is not None:
        turn_handling["endpointing"] = {"min_delay": cfg["min_delay"]}
    stt_ = IdSTT(**stt_kwargs)
    session = AgentSession(stt=stt_, llm=sarvam.LLM(model=a.llm), tts=tts,
                           vad=None, turn_handling=turn_handling)

    state = {"agent": "initializing"}
    items = []

    @session.on("agent_state_changed")
    def _st(ev):
        state["agent"] = ev.new_state

    @session.on("conversation_item_added")
    def _item(ev):
        if isinstance(ev.item, ChatMessage) and ev.item.role in ("user", "assistant"):
            items.append({"wall": time.time(), "role": ev.item.role, "text": ev.item.text_content,
                          "metrics": {k: v for k, v in dict(ev.item.metrics).items()
                                      if isinstance(v, (int, float))}})

    tool_calls = []

    @session.on("function_tools_executed")
    def _tools(ev):
        for c in ev.function_calls:
            tool_calls.append({"wall": time.time(), "name": c.name, "args": c.arguments})

    TeedAgent.events = []
    TeedAgent.llm_calls = []
    src = ReactiveInput(sr)
    sink = RealtimeSink()
    session.input.audio = src
    session.output.audio = sink
    await session.start(agent=TeedAgent(blog.MOCK_BORROWER))
    while src.t0 is None:
        await asyncio.sleep(0.01)
    stats = {"max_loop_lag_ms": 0.0}
    lag = asyncio.create_task(watch_loop_lag(stats))

    turns = []
    opener_ok = await wait_agent_done(state, sink, 0.0, 20.0)
    for text, line in lines:
        await asyncio.sleep(THINK_S)
        t_end = await src.say(line)
        t_start = t_end - len(line) / sr
        ok = await wait_agent_done(state, sink, t_end, NO_REPLY_S + 30.0)
        snd = next((s for s in sink.starts if s > t_end), None)
        turns.append({"text": text, "start": t_start, "end": t_end,
                      "first_sound": snd, "reply_ok": ok and snd is not None and snd - t_end < NO_REPLY_S})
    lag.cancel()
    src.close()

    t0 = src.t0

    def in_turn(w: float, k: int) -> bool:
        nxt = turns[k + 1]["start"] if k + 1 < len(turns) else float("inf")
        return turns[k]["start"] <= w < nxt
    rel = lambda w: None if w is None else round(w - t0, 3)  # noqa: E731
    row = {
        "exp": "blog_e2e", "config": a.config, "config_detail": {**cfg, "llm": a.llm, "mode": "codemix", "vad": None,
                                                                  "tts_sr": SR_TTS},
        "caller": a.caller, "take": a.take,
        "started_at": dt.datetime.fromtimestamp(t0).isoformat(timespec="seconds"),
        "host": platform.node(), "livekit_agents": md.version("livekit-agents"),
        "livekit_plugins_sarvam": md.version("livekit-plugins-sarvam"),
        "max_loop_lag_ms": round(stats["max_loop_lag_ms"], 1), "opener_ok": opener_ok,
        "turns": [{**t, "start": rel(t["start"]), "end": rel(t["end"]), "first_sound": rel(t["first_sound"]),
                   "response_ms": None if t["first_sound"] is None else round((t["first_sound"] - t["end"]) * 1000),
                   # requests started between this line's last word and the next line (preemptive
                   # LLM calls that LiveKit discarded included; a tool turn has two LLM calls)
                   "llm_completion_ids": [c["id"] for c in TeedAgent.llm_calls
                                          if in_turn(c["wall"], k)],
                   "tts_request_ids": [getattr(st, "_server_request_id", None) for w, st in tts.opened
                                       if in_turn(w, k)]}
                  for k, t in enumerate(turns)],
        "stt_events": [[rel(e["wall"]), e["type"], e["text"]] for e in TeedAgent.events],
        "user_commits": [[rel(c["wall"]), c["text"], c["metrics"]] for c in items if c["role"] == "user"],
        "agent_items": [[rel(c["wall"]), c["text"], c["metrics"]] for c in items if c["role"] == "assistant"],
        "tool_calls": [[rel(c["wall"]), c["name"], c["args"]] for c in tool_calls],
        "sound_starts": [rel(t) for t in sink.starts],
        # Sarvam request ids, so each turn can be matched to Sarvam's logs. The STT is one realtime
        # connection per call; LLM and TTS ids are per request, with the time each started.
        "sarvam_ids": {
            "stt": [{"opened": rel(w), "request_id": getattr(s, "_request_id", None) or None,
                     "session_id": getattr(s, "_session_id", None) or None} for w, s in stt_.opened],
            "llm": [{"start": rel(c["wall"]), "first_chunk": rel(c["first_chunk"]), "completion_id": c["id"]}
                    for c in TeedAgent.llm_calls],
            "tts": [{"start": rel(w), "client_request_id": getattr(s, "_client_request_id", None),
                     "server_request_id": getattr(s, "_server_request_id", None)} for w, s in tts.opened],
        },
    }
    out_dir = BENCH / "results" / dt.date.today().isoformat()
    out_dir.mkdir(parents=True, exist_ok=True)
    with open(out_dir / f"{a.out}.jsonl", "a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    await session.aclose()
    await tts.aclose()
    await http_context._close_http_ctx()
    return row


def parse_args():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", choices=sorted(CONFIGS), required=True)
    ap.add_argument("--caller", required=True, help="recording in bench/callers, without extension")
    ap.add_argument("--take", type=int, default=1)
    ap.add_argument("--llm", default="sarvam-105b-conversations")
    ap.add_argument("--max-lines", type=int, default=0, help="only the first N caller lines (0 = all)")
    ap.add_argument("--out", default="blog_e2e", help="output file name, without .jsonl")
    return ap.parse_args()


if __name__ == "__main__":
    args = parse_args()
    r = asyncio.run(main(args))
    rs = [t["response_ms"] for t in r["turns"]]
    print(json.dumps({"config": r["config"], "caller": r["caller"], "lag": r["max_loop_lag_ms"],
                      "response_ms": rs}, ensure_ascii=False))
