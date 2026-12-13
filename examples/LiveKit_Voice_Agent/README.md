# Voice agent on LiveKit with Sarvam

A Hinglish voice agent built on [LiveKit Agents](https://github.com/livekit/agents) with Sarvam's speech and language models. It calls a borrower about an upcoming EMI for a made-up lender, Sahaj Finance, tells them what they owe and by when, and records the date they promise to pay.

This is the code from the blog post *Build a voice agent on LiveKit with Sarvam*.

| Stage | Sarvam model | In the code |
| --- | --- | --- |
| Speech-to-text | Saaras v4, realtime | `sarvam.STTRealtime(model="saaras:v4", mode="codemix")` |
| LLM | Sarvam 105B, conversation model | `sarvam.LLM(model="sarvam-105b-conversations")` |
| Text-to-speech | Bulbul v4 Flash | `sarvam.TTS(model="bulbul:v4-flash", speaker="shubh_enhi_banking")` |

All three run with one Sarvam API key, through the Sarvam plugin for LiveKit.

## Files

| File | What it is |
| --- | --- |
| `agent.py` | The agent from Section 3 of the post, on default latency settings |
| `agent_tuned.py` | The same agent with per-turn timing (Appendix A) and lower latency settings (Appendix B) |
| [`APPENDIX.md`](APPENDIX.md) | The post's appendices: measuring the wait, the five latency changes in detail, and sending only speech to cut the STT bill |
| `requirements.txt` | LiveKit Agents with the Sarvam plugin, pinned to 1.9.1 |
| `.env.example` | The environment variables the agent reads |

## Setup

You need Python 3.10 or later, the [LiveKit CLI](https://docs.livekit.io/home/cli/) and a [Sarvam API key](https://dashboard.sarvam.ai).

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # then set SARVAM_API_KEY
```

Install the LiveKit CLI once. `lk agent console` needs version 2.16.4 or later:

```bash
brew install livekit-cli                       # macOS (or brew upgrade livekit-cli)
curl -sSL https://get.livekit.io/cli | bash    # Linux
winget install LiveKit.LiveKitCLI              # Windows
```

## Run it

Talk to the agent through your laptop's microphone and speakers:

```bash
lk agent console agent.py
```

The first start takes about 20 seconds. The terminal prints interim and final transcripts as you speak.

To try the tuned settings and see the timing for every turn:

```bash
lk agent console agent_tuned.py
```

For a browser front end, set `LIVEKIT_URL`, `LIVEKIT_API_KEY` and `LIVEKIT_API_SECRET` in `.env` from your LiveKit Cloud project, then run `lk agent dev agent.py`.

## How it works

- **Sarvam ends each turn.** `vad=None` and `turn_detection="stt"` mean the agent runs no voice activity detector of its own. Saaras decides when the caller has stopped speaking, and LiveKit ends the turn after its endpointing delay.
- **The opener is fixed text.** `session.say` speaks the greeting without waiting for the LLM, so the agent always says it is an automated assistant. The prompt tells the LLM the greeting has already happened.
- **Borrower details come from the dispatch.** For an outbound call, pass the borrower as JSON in the job metadata, for example `{"first_name": "...", "emi_inr": "...", "due_date": "..."}`. With no metadata, as in console mode, the agent uses a mock borrower.
- **The tool is a stub.** `record_promise_to_pay` doesn't save anything. Connect it to your own system. Its return value goes back to the LLM and steers the next reply.
- **Today's date is in the prompt,** so "next Friday" becomes the right `YYYY-MM-DD`.

## Tuning latency

Most of the wait after the caller stops talking is spent making sure they have finished, not in the models. `agent_tuned.py` changes two settings:

| Setting | Default | In `agent_tuned.py` |
| --- | --- | --- |
| LiveKit `endpointing.min_delay` | 0.5 s | 0.2 s |
| Sarvam `vad_min_silence_ms` on `saaras:v4` | 1000 ms | 300 ms |

A shorter silence window answers sooner but cuts off callers who pause mid-sentence more often. Change one setting at a time, and measure both the reply time and how often the agent talks over the caller.

LiveKit's `e2e_latency` starts when Sarvam signals the end of speech, which is after Sarvam's silence window. The caller waits a little longer than that number shows. To measure what the caller hears, record calls and time each turn from the caller's last word to the agent's first sound.

## Versions

Tested on `livekit-agents[sarvam]==1.9.1`. The LiveKit Agents 2.0 beta renames `AgentSession` to `VoiceSession`, so this code needs changes to run there.

## License

[MIT](LICENSE)
