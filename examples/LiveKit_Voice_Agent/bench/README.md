# Latency benchmark

The harness behind the post's reply-time numbers (Table 1, Table 2 and Figure 4). It plays scripted caller audio into a real `AgentSession` running `agent.py`'s `EmiAgent`, with Sarvam STT, LLM and TTS, and times each reply as the caller would hear it.

The post's numbers come from `bench/results/2026-12-08/` (240 caller turns on livekit-agents 1.9.1). The earlier `bench/results/2026-12-04/` run is kept for comparison.

**Reply time** runs from the caller's last voiced sample to the agent's first audio frame. A real-time sink plays the agent's audio. The caller waits for the opener, then says each line 0.8 s after the agent goes quiet. Input arrives in 10 ms frames, each delivered once its 10 ms has passed, as from a microphone.

| Config | Settings |
| --- | --- |
| `blog` | `agent.py` as published: fast stream, Sarvam's default silence window, LiveKit's default `min_delay` |
| `tuned` | `agent_tuned.py`: fast stream, `vad_min_silence_ms=300`, `min_delay` 0.2 |
| `defaults_balanced` | Plugin defaults: balanced stream, default silence window and `min_delay` |

## Run it

Install the requirements and set `SARVAM_API_KEY` in `.env`, as for the agent. Then:

```bash
python bench/make_corpus.py              # caller recordings in bench/callers/ (Bulbul TTS, once)
python bench/run_all.py                  # 3 configs x 8 calls x 10 lines, about an hour
python bench/blog_e2e_summary.py bench/results/<date>/blog_e2e.jsonl
```

`blog_e2e_summary.py` prints reply time and the stage breakdown for each config: Sarvam end of speech, final transcript, LiveKit's commit, LLM first token, TTS first audio, and LiveKit's own `e2e_latency`. It also counts cut-offs, a caller line split into two user turns.

Run on a quiet machine: other load shows up as event-loop lag, which each row records in `max_loop_lag_ms`. The caller voices are synthetic, so they pause more cleanly than real callers. Treat the cut-off counts as a comparison between settings.
