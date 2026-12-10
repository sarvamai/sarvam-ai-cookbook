# Results behind the post, 8 Dec 2026

The post's reply-time numbers (Table 1, Table 2, Figure 3 and Figure 4) come from this run. It replaces the 4 Dec run in `../2026-12-04/`, which is kept for comparison. Since then Sarvam shipped a faster Bulbul v4 Flash: time to first audio dropped from about 210 ms to about 110 ms.

- 3 configs × 8 calls × 10 caller lines = 240 caller turns, 80 per config. The calls are 4 scripts, each in 2 voices.
- `livekit-agents[sarvam]==1.9.1`, `livekit-plugins-sarvam` 1.9.1, `sarvam-105b-conversations`, `bulbul:v4-flash`.
- Harness: `bench/run_all.py` at commit 131d5d8, run on 8 Dec 2026 between 16:29 and 18:08 IST on a Windows laptop. Event-loop lag stayed under 330 ms in every call (under 50 ms in 8 of 24).
- The laptop went into standby during two calls, and a third had a 1.1 s stall. Those three calls were run again and replaced; nothing else was dropped.
- Sarvam's codemix finals came back formatted. `blog_e2e_summary.py` checks this.

| File | What it is |
| --- | --- |
| `blog_e2e.jsonl` | Raw rows, one per call, as `blog_e2e.py` writes them. The hostname is replaced with `bench-laptop`. |
| `summary.md` | `python bench/blog_e2e_summary.py bench/results/2026-12-08/blog_e2e.jsonl` |
| `per_turn.csv` | One row per caller line, with the same columns as `../2026-12-04/per_turn.csv`. |

Medians in ms, with p90 in brackets:

| Config | Reply time | End of speech | Final transcript | LLM first token | TTS first audio | First partial | Cut-offs |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `defaults_balanced` | 1,785 (1,877) | 1,205 | 246 | 142 | 108 | 1,859 | 0 of 80 |
| `blog` | 1,809 (1,884) | 1,215 | 176 | 146 | 112 | 925 | 0 of 80 |
| `tuned` | 1,036 (1,318) | 508 | 234 | 148 | 108 | 918 | 7 of 80 |

In the `tuned` rows, a reply time near 0 or a negative `commit_to_sound_ms` is a cut-off: the agent started answering before the caller had finished the line.
