# How to build voice agents with LiveKit and Sarvam APIs

## Introduction

Sarvam's latest models and plugin are now live on LiveKit, so you can build a fast voice agent on Sarvam's speech and language models with one API key.

This guide builds a voice agent that makes EMI reminder calls in Hinglish. It shows where a voice agent's delay comes from, and five changes that cut the wait after the caller stops talking from **1.79 s to 1.04 s** at the median, with every setting still under your control.

## What's included

- **A working agent:** a Hinglish EMI-reminder agent on LiveKit Agents, using Saaras V4 (speech-to-text), Sarvam 105B-Conversations (LLM) and Bulbul V4 Flash (text-to-speech). The full code is in the [companion repo](https://github.com/sarvamai/sarvam-ai-cookbook/tree/main/examples/LiveKit_Voice_Agent).
- **A settings reference:** what each turn-detection, STT, LLM, TTS and interruption setting does.
- **A latency budget and results:** a per-stage target, the five changes, and before/after measurements.
- **Troubleshooting:** the common symptoms and their usual fixes.

## TL;DR

- **What you build:** an EMI-reminder agent that speaks Hinglish, on LiveKit, with Saaras (STT), Sarvam 105B-Conversations (LLM) and Bulbul (TTS) wired in through the LiveKit plugin.
- **Where the delay comes from:** mostly from waiting to be sure the caller has finished, not from the models. On defaults the caller waits through two timers: Sarvam's 1 second silence window, then LiveKit's 0.5 second endpointing delay.
- **What cuts it:** lower LiveKit's endpointing delay, shorten the silence window, keep every step streaming, use an LLM that doesn't reason before answering, and keep the TTS connection warm.
- **Result:** median response time drops from 1.79 s to 1.04 s, which is 0.75 s faster and more than 40% less wait.

## Prerequisites and setup

- Python 3.10 or later
- The [LiveKit CLI](https://docs.livekit.io/home/cli/), version 2.16.4 or later
- A Sarvam API key from [dashboard.sarvam.ai](https://dashboard.sarvam.ai/)

The agent was built on LiveKit Agents 1.9.1.

```sh
git clone https://github.com/sarvamai/sarvam-ai-cookbook.git
cd sarvam-ai-cookbook/examples/LiveKit_Voice_Agent
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # set SARVAM_API_KEY
lk agent console agent.py
```

`SARVAM_API_KEY` is the only key console mode needs. For a browser front end, add `LIVEKIT_URL`, `LIVEKIT_API_KEY` and `LIVEKIT_API_SECRET` from your LiveKit Cloud project and run `lk agent dev agent.py`. For the integration walkthrough, see [Build a voice agent with LiveKit](https://docs.sarvam.ai/api/integration/build-voice-agent-with-live-kit) in the Sarvam docs.

## 1. What a voice agent is, and how it replies

A voice agent is an application that listens to the caller, works out what they said, answers in speech, and can act during the call through tools, for example by looking up an account or booking a callback.

The model behind it may be the same one you'd put behind a chatbot, but the conversation works differently. In a chat, the user presses send, so the agent always knows when their turn is over, and a reply that takes three seconds goes unnoticed. In a live conversation:

- **The agent has to decide when the caller is done.** All it has is a stream of audio. Callers pause mid-sentence ("My EMI is due on the... um... fifth"), so ending the turn at the first silence cuts them off, and waiting too long makes every reply slow.
- **Silence is noticed.** A two-second gap in a chat window is invisible. On a call, it sounds like the line dropped.
- **The caller can interrupt.** When they talk over the agent, it has to stop at once, drop what it was about to say, and remember only the part the caller actually heard.

### 1.1 The pipeline, and where the time goes

The agent is a cascaded pipeline, often called STT-LLM-TTS: separate models chained in a row, each doing one job and passing its output to the next.

```mermaid
flowchart LR
    A[Caller audio] --> V[VAD and turn detection]
    V --> S[STT<br/>Saaras V4]
    S --> L[LLM<br/>Sarvam 105B-Conversations]
    L --> T[TTS<br/>Bulbul V4 Flash]
    T --> B[Agent audio]
```

*Figure 1. The cascaded pipeline. Sarvam provides the STT, LLM and TTS.*

- **VAD and turn detection:** VAD (voice activity detection) is a small model that marks each slice of audio as speech or not. In this demo, both VAD and turn detection run on Sarvam's side, inside the STT connection. Sarvam's VAD is the default (`endpointing="vad"`).
- **STT:** turns the caller's audio into text while they are still speaking.
- **LLM:** reads the transcript and the conversation so far, writes the reply, and calls tools.
- **TTS:** turns the reply into audio.

Every stage, and every network hop between stages, adds to the wait between the caller's last word and the agent's first sound.

## 2. How LiveKit and Sarvam work together

There are three pieces: your agent, Sarvam and LiveKit.

**Your agent** is a Python program that you write and run on your own server. It holds everything specific to your use case: what the agent says, which tools it can call, and which models and settings it uses.

**Sarvam** provides the three models the agent talks through, all with a single API key:

- Saaras V4 turns the caller's speech into text.
- Sarvam 105B-Conversations reads that text and writes the reply.
- Bulbul V4 Flash turns the reply into speech.

**LiveKit** covers everything outside the models. Its servers carry audio between the caller and your agent, whether the call comes from a browser, an app or a phone line. Inside your agent, its open-source Python framework, LiveKit Agents, decides when a turn has ended, handles interruptions, passes text from one model to the next and times each step.

The Sarvam plugin connects LiveKit Agents to Sarvam's models. Install it, name the models you want in your agent's code, and the plugin opens and manages the connections to Sarvam.

```mermaid
flowchart LR
    C[Caller<br/>browser, app or phone] <-->|audio| LK[LiveKit<br/>rooms and transport]
    LK <-->|audio and events| AG[Your agent<br/>LiveKit Agents + Sarvam plugin]
    AG <-->|STT, LLM, TTS| SV[Sarvam APIs<br/>api.sarvam.ai]
```

*Figure 2. The agent sits between LiveKit, which carries the call, and Sarvam, which runs the models.*

Here is one call from start to finish, for an agent running in production:

1. **You start your agent.** It registers with LiveKit and waits for calls.
2. **A caller connects.** LiveKit puts them in a room, whether they come from a browser over WebRTC or from a phone over a SIP trunk.
3. **Your agent joins the call.** It starts a new process for the call and joins the room as the second participant.
4. **The caller speaks.** Their audio goes through LiveKit and your agent to Saaras (STT), which sends back the transcript.
5. **The agent replies.** Sarvam 105B-Conversations (LLM) writes the reply, Bulbul (TTS) turns it into audio, and LiveKit plays it to the caller.
6. **The call ends.** Steps 4 and 5 repeat until the caller hangs up. Then LiveKit closes the room.

By default, LiveKit dispatches your agent to every new room. To stop that, set `agent_name="..."` in the decorator. Your agent then joins only the rooms that request it by that name, which is usually how you'll run it in production.

## 3. Build the agent

The demo agent makes EMI reminder calls in Hinglish for Sahaj Finance, a made-up lender. It tells the borrower how much they owe and by when, then records the date they promise to pay.

The whole agent is one file, [`agent.py`](https://github.com/sarvamai/sarvam-ai-cookbook/blob/main/examples/LiveKit_Voice_Agent/agent.py). The part that wires up the models is the session:

```python
tts = sarvam.TTS(
    target_language_code="hi-IN",
    model="bulbul:v4-flash",
    speaker="shubh_enhi_banking",
    speech_sample_rate=16000,
    output_audio_codec="linear16",  # raw PCM: no MP3 decoding per chunk
)
tts.prewarm()  # open the TTS WebSocket now, while the room connects

session = AgentSession(
    stt=sarvam.STTRealtime(
        model="saaras:v4", language="hi-IN", stream_type="fast", mode="codemix"
    ),
    llm=sarvam.LLM(model="sarvam-105b-conversations"),
    tts=tts,
    vad=None,  # Sarvam's server-side VAD ends each turn.
    turn_handling={"turn_detection": "stt"},
)
```

A few things in this file are worth pointing out before the settings:

- **`vad=None`** turns off the agent's own voice activity detector. Sarvam's speech-to-text decides when the caller has stopped speaking, and the agent picks up interruptions from Sarvam's partial transcripts. To send Sarvam only the speech and drop the silences, try the experimental gate in Appendix C of the repo.
- **The opener is fixed text** spoken with `session.say`, so the agent starts without waiting for the LLM and always says it's automated. With `allow_interruptions=False` the caller can't cut it off and nothing they say during it is heard, so keep it short. The prompt tells the LLM the greeting is done, so it doesn't repeat it.
- **The prompt lists today and the next 14 days** with their weekdays, so the LLM looks up "next Friday" instead of working it out, and passes the right `YYYY-MM-DD` to `record_promise_to_pay`.

To run it, install the LiveKit CLI (2.16.4 or later; the repo README has the command for your OS), then run `lk agent console agent.py` and talk to the agent through your laptop's mic and speakers. When you want a browser front end, the same file runs with `lk agent dev agent.py` and your LiveKit Cloud keys.

## 4. What each setting does

These settings decide how the call feels: when the agent replies, what it hears, what it says and how it sounds. All of them are set in the entrypoint function in `agent.py`, where the agent creates its text-to-speech and its `AgentSession`.

### 4.1 Turn detection

The agent knows the caller has finished when it hears a stretch of silence, called the silence window. Set it too short and the agent cuts off callers who pause mid-sentence. Set it too long and every reply comes late. There are three ways to end a turn:

| Method | LiveKit setting | How it works | Trade-off |
| --- | --- | --- | --- |
| VAD silence | `turn_handling={"turn_detection": "vad"}` | The LiveKit VAD plugin (Silero) runs in the agent. When it hears no speech for a fixed time, the turn ends. | Simple. Cuts people off, or waits too long. |
| STT end-of-speech | `turn_handling={"turn_detection": "stt"}` | Saaras V4 detects speech start and end on its server and sends an end-of-speech event to LiveKit. | Fewer moving parts. You tune the silence window at the STT. Works only with STT providers that send these events. |
| Turn-detection model | `turn_handling={"turn_detection": MultilingualModel()}` | A small model trained only for turn detection predicts whether the user has finished speaking. | Fewer cut-offs. Adds a model call, and coverage depends on language. |

Set turn detection inside `turn_handling`. The flat `turn_detection=` keyword on `AgentSession` is deprecated.

The demo uses the second, `"stt"`: Saaras tells the agent when the caller has stopped speaking, and LiveKit ends the turn after a short extra wait called the endpointing delay.

### 4.2 Speech-to-text

The demo uses Sarvam's realtime WebSocket, which the plugin exposes as `sarvam.STTRealtime`, with `model="saaras:v4"`. Always pass the model explicitly: the plugin default is the previous realtime model.

Saaras V4 transcribes 23 languages, handles Hinglish in a single stream, and takes 8 kHz phone audio as well as 16 kHz. The demo sets three things:

- **Language.** `language="hi-IN"` is more accurate than auto-detect. Use `language="auto"` only when the caller's language is unknown.
- **Mode.** Saaras has five output modes: `transcribe`, `codemix`, `translit`, `translate` and `verbatim`. The demo uses `codemix`, which writes English words in Latin script, the way callers mix them in: मुझे कल सुबह 9 बजे doctor के पास जाना है।
- **Stream type.** `stream_type="fast"` returns partial transcripts at a shorter interval than the default balanced stream, so the agent can notice interruptions sooner.

### 4.3 The language model

The demo uses `sarvam-105b-conversations`, the version of Sarvam 105B built for multi-turn conversation. It skips the reasoning step, so the first token arrives without a thinking delay. The plugin routes requests to the right endpoint.

The agent has one tool, `record_promise_to_pay`. Its return value goes back to the LLM as text, so it can also tell the agent what to say next.

### 4.4 Text-to-speech

The demo uses Bulbul V4 Flash, set up like this:

- **Pick the persona by style.** A speaker ID has three parts: `voice_language_style`. `shubh_enhi_banking` is the voice Shubh, speaking mixed English and Hindi in a banking style, which suits a payment reminder. Bare names such as `shubh` are rejected.
- **Set the language code.** `target_language_code` decides how Bulbul reads numbers and dates.
- **Write each language in its own script.** Write Hindi in Devanagari and English in Latin. Romanized Hindi hurts pronunciation.
- **Keep sentences short.** Bulbul V4 Flash pauses at punctuation.
- **Match the sample rate to the line.** The demo uses 16 kHz for browser calls. Use 8 kHz for phone calls.
- **Open the WebSocket early.** Call `tts.prewarm()` at the top of your entrypoint so the socket opens while the room connects.

### 4.5 Interruptions

When a caller talks over the agent, the agent should stop at once. With `vad=None` there's no voice detector, so LiveKit watches Saaras's partial transcripts instead. As soon as a partial arrives while the agent is speaking, LiveKit pauses the audio. When the final transcript comes in, the rest of the reply is dropped, and only what the caller actually heard stays in the conversation. If no final arrives within 2 seconds (`false_interruption_timeout`), LiveKit treats it as a false alarm and the agent carries on.

So the agent can stop only as fast as the first partial arrives, which is why the demo uses `stream_type="fast"`. In our tests, the first partial came about 0.9 seconds after the caller started speaking, compared with about 1.9 seconds in the default balanced mode.

Any text counts, though, so a quick "हाँ" while the agent is talking stops it too. To require two words, set `"interruption": {"min_words": 2}` in `turn_handling`.

## 5. Measure and cut latency

This section tracks one number: the time from the caller's last word to the agent's first sound. On default settings, our agent took 1.79 seconds at the median. Below, we set a target for that number and go through the changes that brought it down to 1.04 seconds.

### 5.1 The target

We aimed for under one second. People leave 200 to 500 milliseconds between turns, so conversations feel natural and flow without awkward pauses. Table 1 splits that second across the stages of the pipeline, so when the total runs over, you know which stage to look at.

| Stage | What to measure | Measured on the demo (tuned) |
| --- | --- | ---: |
| VAD and end of turn | Last word to Sarvam's end-of-speech signal | ~500 ms |
| STT | Time to final transcript | ~250 ms |
| LLM | Time to first token (TTFT) | < 150 ms |
| TTS | Time to first byte (TTFB) | 110 ms |
| Network | Hops between your agent and each model | 35 ms round trip to `api.sarvam.ai` |
| **Total** | Caller's last word to agent's first sound | **1.04 s median** |

*Table 1. Latency budget per stage. Medians from the tuned run: 80 caller turns on livekit-agents 1.9.1. The stages run mostly one after another, so the rows add up to about the total.*

The largest number in the table is the 500 milliseconds the agent spends waiting to be sure the caller has finished, which is why most of the changes below go after that wait.

### 5.2 What to change

We made five changes, in the order they paid off. Figure 3 shows which part of the wait each one shortens.

```text
Caller stops talking
 |-- Sarvam silence window (1000 ms default) --|-- LiveKit endpointing (0.5 s default) --|-- STT final --|-- LLM first token --|-- TTS first byte --| Agent speaks
        ^ change 2: vad_min_silence_ms               ^ change 1: min_delay                   ^ change 3: preemptive generation     ^ change 4: fast LLM    ^ change 5: prewarm
```

*Figure 3. One reply on default settings, and the part of the wait each change shortens. Not to scale.*

1. **Lower LiveKit's endpointing delay.** LiveKit waits 0.5 seconds after Sarvam says the caller has stopped. Set `endpointing.min_delay` to `0.2` in `turn_handling` as a first step. Going lower, to `0.07`, saves only about 10 to 30 ms more.
2. **Shorten Sarvam's silence window.** `vad_min_silence_ms`, an argument to `sarvam.STTRealtime`, is 1000 by default on `saaras:v4`. Try 700, then 500, then 300, and count cut-offs at each step.
3. **Let the LLM start early.** Leave preemptive generation on, so the LLM starts on the final transcript while LiveKit is still waiting.
4. **Use an LLM that starts answering fast.** Time to first token matters most, so avoid models that reason before they answer, or turn reasoning off.
5. **Keep the TTS connection open, and run close to Sarvam.** Call `tts.prewarm()` at startup, and run the agent in the same region as Sarvam's endpoints.

The first two changes look like this:

```python
stt = sarvam.STTRealtime(
    model="saaras:v4", language="hi-IN", stream_type="fast", mode="codemix",
    vad_min_silence_ms=300,  # default 1000
)
session = AgentSession(
    stt=stt, llm=llm, tts=tts, vad=None,
    turn_handling={
        "turn_detection": "stt",
        "endpointing": {"min_delay": 0.2},  # default 0.5
    },
)
```

[`agent_tuned.py`](https://github.com/sarvamai/sarvam-ai-cookbook/blob/main/examples/LiveKit_Voice_Agent/agent_tuned.py) in the repo is the same agent with these settings and per-turn timing printed to the terminal.

### 5.3 Results

Table 2 and Figure 4 compare the agent on plugin defaults with the agent after the five changes.

| Setting | Median response time | 90th percentile | Cut-offs per 100 turns |
| --- | ---: | ---: | ---: |
| Plugin defaults (balanced stream, 1 s silence, 0.5 s delay) | 1.79 s | 1.88 s | 0 |
| Tuned (fast stream, 300 ms silence, 0.2 s delay) | 1.04 s | 1.32 s | 9 |

*Table 2. Response time and cut-offs, before and after tuning. Scripted calls on livekit-agents 1.9.1, 80 caller turns per row (4 scripts, 2 voices). Both rows run this agent with `sarvam-105b-conversations`. The `agent.py` in the repo uses the fast stream with the other defaults, and measured about the same as the defaults row: 1.81 s median. The tuned row sets `stream_type="fast"`, `vad_min_silence_ms=300` and `min_delay=0.2`. The caller voices are synthetic (Sarvam's Bulbul TTS at 16 kHz). They pause more cleanly than real callers, so read the cut-offs as a comparison between settings, not as a real-call rate.*

![Reply time before and after tuning](images/reply_time_before_after.svg)

*Figure 4. Reply time, before and after tuning.*

Tuning cut the median reply time from 1.79 to 1.04 s, and the 90th percentile from 1.88 to 1.32 s. That's close to the one-second target but not under it. Of the 1.04 s, about 0.5 goes to Sarvam's 300 ms silence window, about 0.25 s to the final transcript, and about 0.25 s to the LLM's first token and the first TTS audio.

The cost is cut-offs. With the shorter silence window, the agent talked over callers in 7 of 80 turns, about one in eleven, compared with none on default settings. Measure reply time and cut-offs on real calls, and lengthen the silence window if cut-offs climb.

## 6. Common problems and next steps

| Symptom | Likely cause and fix |
| --- | --- |
| The agent talks over the caller | Silence window too short, or noise triggers speech starts. Lengthen it in 100 ms steps and clean the audio. |
| The agent stops on every "haan" | Raise `interruption.min_words` to 2, then check that one-word stops such as "ruko" still work. Measure on real clips. |
| A long pause before every reply | Read `end_of_turn_delay` first. In STT turn mode, the 0.5 second `endpointing.min_delay` default shows up there. Then check whether you use a reasoning LLM. |

From here:

- Get a Sarvam API key and read the [speech-to-text docs](https://docs.sarvam.ai).
- Read the Sarvam docs for LiveKit: [build a voice agent](https://docs.sarvam.ai/api/integration/build-voice-agent-with-live-kit) and [LiveKit in production](https://docs.sarvam.ai/api/integration/livekit-production-best-practices).
- Compare `codemix` with `transcribe` on your own calls.
- Test phone audio at 8 kHz before you launch. Lab audio is cleaner than a real line.
- Run the [appendix and benchmarks](https://github.com/sarvamai/sarvam-ai-cookbook/tree/main/examples/LiveKit_Voice_Agent) from the companion repo on your own setup.

This LiveKit plugin was built with contributions from Dhruv Kant Ladia and Neil Gudwala at Sarvam.
