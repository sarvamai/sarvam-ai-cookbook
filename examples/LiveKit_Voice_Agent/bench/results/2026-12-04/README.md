# Results behind the post, 4 Dec 2026

The post's reply-time numbers (Table 1, Table 2 and Figure 4) come from this run.

- 3 configs × 8 calls × 10 caller lines = 240 caller turns, 80 per config. The calls are 4 scripts, each in 2 voices.
- `livekit-agents[sarvam]==1.9.1`, `livekit-plugins-sarvam` 1.9.1, `sarvam-105b-conversations`, `bulbul:v4-flash`.
- Harness: `bench/run_all.py` at commit 08f866c, run on 4 Dec 2026 between 13:42 and 14:35 IST. All 24 calls had event-loop lag under 50 ms.
- Sarvam's codemix finals came back formatted. `blog_e2e_summary.py` checks this.

| File | What it is |
| --- | --- |
| `blog_e2e.jsonl` | Raw rows, one per call, as `blog_e2e.py` writes them. The hostname is replaced with `bench-mac`. |
| `summary.md` | `python bench/blog_e2e_summary.py bench/results/2026-12-04/blog_e2e.jsonl` |
| `per_turn.csv` | One row per caller line. The columns are the ones `blog_e2e_summary.py` computes, plus `first_partial_ms`. |

`per_turn.csv` columns, all in ms:
- `response_ms`: the caller's last voiced sample to the agent's first audio frame.
- `eos_ms`: last voiced sample to Sarvam's end-of-speech.
- `eos_to_final_ms`: end-of-speech to the final transcript.
- `commit_ms`: last voiced sample to LiveKit committing the user turn.
- `end_of_turn_delay`, `transcription_delay`, `llm_node_ttft`, `tts_node_ttfb`, `e2e_latency`: LiveKit's own metrics.
- `first_partial_ms`: the line's first voiced sample to the first non-empty interim transcript.
- `cutoffs`: how many extra user turns LiveKit committed while the line was still playing.
- `tool`: 1 if the agent called a tool before its reply.

Medians, with p90 in brackets:

| Config | Reply time | End of speech | Final transcript | LLM first token | TTS first audio | First partial | Cut-offs |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `defaults_balanced` | 1,894 (2,062) | 1,200 | 250 | 128 | 212 | 1,862 | 0 of 80 |
| `blog` | 1,898 (2,101) | 1,193 | 185 | 125 | 213 | 906 | 0 of 80 |
| `tuned` | 1,098 (1,231) | 495 | 248 | 124 | 208 | 883 | 10 of 80 |

In the `tuned` rows, a reply time near 0 or a negative `commit_to_sound_ms` is a cut-off: the agent started answering before the caller had finished the line.
