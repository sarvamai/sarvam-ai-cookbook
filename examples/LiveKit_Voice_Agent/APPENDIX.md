# Appendix

The appendices to the blog post *Build a voice agent on LiveKit with Sarvam*.

## Appendix A: Measure the wait

Add timing before you change any setting, so you can see what each change actually does. LiveKit attaches timing metrics to every message in the conversation. The handler below reads them in the `conversation_item_added` event and prints them for every turn. Don't use the older session-level `metrics_collected` event, which is deprecated. For token and audio usage, use `session_usage_updated`. LiveKit measures this for you: every turn reports its end-to-end latency, broken down into STT delay, end-of-turn wait, LLM time to first token and TTS time to first byte. See LiveKit's [session traces and metrics](https://docs.livekit.io/reference/agents/session-traces/) reference, or the Agent insights dashboard on LiveKit Cloud. One caveat: LiveKit starts its clock when Sarvam signals the caller has stopped, which is after Sarvam's silence window, so the caller waits a little longer than the number LiveKit reports.

```python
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
        # STTRealtime reports transcription_delay correctly. With sarvam.STT in STT turn mode, it reads ~0
        # until livekit/agents#7114 ships.
        print(
            f"end_of_turn_delay={m.get('end_of_turn_delay')} "
            f"transcription_delay={m.get('transcription_delay')}"
        )
```

For each agent reply, the handler prints `e2e`, the total wait as LiveKit measures it, along with `llm_ttft`, how long Sarvam 105B took to start writing, and `tts_ttfb`, how long Bulbul took to start speaking. For each caller turn, it prints `end_of_turn_delay`, how long LiveKit waited before ending the turn, which includes its 0.5 second endpointing delay, and `transcription_delay`, how long the final transcript took.

These numbers miss part of the wait. LiveKit starts its clock when Sarvam signals that the caller has stopped speaking, but Sarvam only sends that signal after its silence window, 1 second of quiet by default. So the caller waits longer than `e2e` shows. To measure what the caller actually hears, record calls and time each turn from the caller's last word to the agent's first sound.

The same gap is why a fast STT doesn't guarantee a fast agent. STT speed is usually quoted as the time from when the caller starts speaking to the first partial transcript, and Sarvam's realtime endpoint, in fast mode, returns that first text about 0.9 s after speech begins. The caller never notices that number. What they notice is the wait after they stop talking, and that wait always includes the silence window, because the STT can't say they have finished until the window closes. Figure 5 shows the two clocks side by side.

![Figure 5](figures/figure-5.png)

*Figure 5. Two clocks run on every turn. Fast first text doesn't help if the silence window is long.*

## Appendix B: The five changes in detail

This appendix goes through the five changes from Section 5.2 in detail. Make them one at a time, and measure after each one.

**1. Lower LiveKit's endpointing delay.** After Sarvam signals that the caller has stopped, LiveKit waits another 0.5 seconds (`endpointing.min_delay`) before it lets the agent reply. Sarvam's silence window has already confirmed the caller is quiet, so this second wait is mostly dead time. The LLM can start during it (change 3), but the caller still hears nothing until it ends, because text-to-speech only starts once the turn is over: `preemptive_tts` is off by default. Start by setting it to 0.2 seconds.

Treat 0.2 as a first step, not a floor. There is a limit to how low it can go: `STTRealtime` sends the end-of-speech signal slightly before the final transcript, so if the delay is too short, LiveKit ends the turn before the transcript arrives and logs "transcript arrives after turn has been committed." Lower it in steps, and if you see that warning, go back up one.

```python
session = AgentSession(
    # ...
    vad=None,
    turn_handling={
        "turn_detection": "stt",
        "endpointing": {"min_delay": 0.2},   # seconds. The default is 0.5. Lower in steps, then measure.
    },
)
```

**2. Shorten Sarvam's silence window.** This is the stretch of quiet Sarvam waits for before it decides the caller has finished, and every turn pays it. Shortening it saves time on every turn, but cut it too far and the agent starts talking over callers who pause mid-sentence. Shorten it in steps and count cut-offs at each one.

- The setting is `vad_min_silence_ms`, an argument to `sarvam.STTRealtime`, and it is 1000 by default on saaras:v4. Try 700, then 500, then 300, for example with `vad_min_silence_ms=700`. The same constructor takes `vad_sot_threshold`, `vad_min_speech_ms` and `vad_prefix_padding_ms`, which can stay on their defaults. Keep `vad_prefix_padding_ms` near its default so the first syllable of each turn isn't clipped.
- Reduce background noise. Noise can register as speech, so the agent thinks the caller is still talking, or has started again. Krisp noise cancellation on LiveKit Cloud helps on phone calls.

**3. Let the LLM start early, and keep audio in its native format.** Leave preemptive generation on. With it, LiveKit sends the transcript to the LLM as soon as the final transcript arrives, before it has confirmed the turn is over, and throws the reply away if the caller keeps talking. That overlaps the LLM's work with the endpointing delay and can save a few hundred milliseconds, at the cost of some wasted tokens, so check your metrics. Also send audio in the format it arrives in, 16 kHz mono for browser calls and 8 kHz for phone calls, and don't resample it twice along the way.

**4. Use an LLM that starts answering fast.** For voice, the number that matters is time to first token (TTFT). Text-to-speech starts speaking the first sentence while the rest is still being written, so how fast the rest arrives matters less. Avoid models that reason before answering, or turn reasoning off.

- On the demo, `sarvam-105b-conversations` started answering in about 125 ms at the median and about 150 ms at the 90th percentile.
- Look at the slow turns, not just the median. Callers remember those turns.
- Keep the prompt and history short, and put the fixed part of the prompt first so prompt caching can help.
- Send easy turns, such as a simple confirmation, to a faster model.

**5. Keep the TTS connection open, and run close to Sarvam.** Call `tts.prewarm()` once at startup, as the demo does, so no reply has to wait for a new connection to open. Run the agent in the same region as Sarvam's endpoints, and as close to your callers as you can. Each reply crosses the network at least ten times, and distance adds to every crossing.

## Appendix C: Cut your STT bill by sending only speech

This is an experimental setup on LiveKit that can help you save on speech-to-text cost. It doesn't make the agent faster. A LiveKit clock bug that affected it is fixed on `main` ([livekit/agents#8806](https://github.com/livekit/agents/pull/8806), merged 3 Dec 2026) but isn't in a release yet, so treat it as experimental until the next `livekit-agents` release.

Sarvam bills for every second of audio you send, and by default LiveKit streams the caller's audio for the whole call, silences included. On a real call the caller is quiet for much of the time, for example whenever the agent is speaking, so a good share of what you pay for is silence.

The agent class below uses a VAD running on your agent to send Sarvam only the audio that matters. It overrides `stt_node`, the step that feeds audio to the STT, and does three things:

- While the caller is silent, it sends nothing, but keeps the last half second of audio in a buffer (the pre-roll).
- When the VAD hears speech, it sends the buffer first, so the first syllable isn't lost, and then the live audio.
- When speech ends, it keeps sending for a short time (the hangover), because Sarvam has to hear some silence to know the turn is over.

![Figure 6](figures/figure-6.png)

*Figure 6. What the agent sends to Sarvam. Silence is dropped, except for a short stretch on either side of each utterance.*

`speech_only_stt.py`

```python
import asyncio
import collections
import time
from collections.abc import AsyncIterable

from livekit import rtc
from livekit.agents import Agent, ModelSettings, inference
from livekit.agents.vad import VADEventType


class SpeechOnlyAgent(Agent):
    def __init__(self, *, vad: inference.VAD, preroll_s=0.5, hangover_s=0.9, **kwargs):
        super().__init__(**kwargs)
        self._gate_vad = vad          # the same VAD object you give to AgentSession
        self._preroll_s = preroll_s   # audio kept from just before speech starts
        self._hangover_s = hangover_s # silence still sent after speech ends

    async def stt_node(self, audio: AsyncIterable[rtc.AudioFrame], model_settings: ModelSettings):
        async for event in Agent.default.stt_node(self, self._speech_only(audio), model_settings):
            yield event

    async def _speech_only(self, audio: AsyncIterable[rtc.AudioFrame]):
        vad_stream = self._gate_vad.stream()
        speaking, send_until = False, 0.0
        preroll, preroll_len = collections.deque(), 0.0

        async def watch_vad():
            nonlocal speaking, send_until
            async for ev in vad_stream:
                if ev.type == VADEventType.START_OF_SPEECH:
                    speaking = True
                elif ev.type == VADEventType.END_OF_SPEECH:
                    speaking = False
                    send_until = time.monotonic() + self._hangover_s

        watcher = asyncio.create_task(watch_vad())
        try:
            async for frame in audio:
                vad_stream.push_frame(frame)
                if speaking or time.monotonic() < send_until:
                    while preroll:
                        yield preroll.popleft()
                    preroll_len = 0.0
                    yield frame
                else:
                    preroll.append(frame)
                    preroll_len += frame.duration
                    while preroll and preroll_len > self._preroll_s:
                        preroll_len -= preroll.popleft().duration
        finally:
            vad_stream.end_input()
            watcher.cancel()
            await asyncio.gather(watcher, return_exceptions=True)
            await vad_stream.aclose()
```

This needs a VAD on your agent, so unlike the main demo it doesn't use `vad=None`. `inference.VAD` runs locally inside the agent, so it isn't another network service. Giving the session a VAD also changes interruptions: LiveKit now detects them from the local VAD's speech events, not from Sarvam's partial transcripts as in the main demo, so re-check your interruption settings. Create one VAD and give the same object to both the session and the agent:

```python
vad = inference.VAD()

class EmiAgent(SpeechOnlyAgent):
    def __init__(self, vad):
        super().__init__(vad=vad, instructions="...same instructions as before...")

session = AgentSession(
    # ... stt, llm, tts as before ...
    vad=vad,
    turn_handling={"turn_detection": "stt"},
)
await session.start(agent=EmiAgent(vad), room=ctx.room)
```

Set the hangover with Sarvam's silence window in mind. Sarvam only ends the turn after it hears more silence than its window, 1 second by default on saaras:v4. The local VAD waits 0.25 seconds before it reports the end of speech, and the hangover adds 0.9 seconds, so Sarvam hears 1.15 seconds of silence, which clears the window. If you shortened `vad_min_silence_ms` in Appendix B, you can shorten the hangover too. To see the saving, compare the STT audio duration reported in `session_usage_updated` with the length of the call. On two scripted calls of 72 and 77 seconds, the gate cut the audio sent to Sarvam by 55 to 60%. We haven't yet confirmed that saving on a Sarvam bill.
