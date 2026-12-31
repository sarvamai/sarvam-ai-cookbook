
## All takes

### blog: 8 takes, 80 caller lines, cut-offs 0 (0 per 100 lines), no reply 0

| Metric (ms) | n | p50 | p90 | min | max |
| --- | --- | --- | --- | --- | --- |
| response_ms | 80 | 1,898 | 2,101 | 1,791 | 2,431 |
| eos_ms | 80 | 1,193 | 1,235 | 1,114 | 1,585 |
| eos_to_final_ms | 80 | 185 | 252 | 82 | 626 |
| commit_ms | 80 | 1,669 | 1,711 | 1,589 | 2,081 |
| commit_to_sound_ms | 80 | 215 | 411 | 196 | 726 |
| end_of_turn_delay | 80 | 500 | 501 | 500 | 653 |
| transcription_delay | 80 | 206 | 278 | 101 | 651 |
| llm_node_ttft | 80 | 125 | 147 | 104 | 166 |
| tts_node_ttfb | 80 | 213 | 371 | 195 | 724 |
| e2e_latency | 80 | 717 | 912 | 698 | 1,251 |
| response_ms, tool turns | 4 | 2,124 | 2,170 | 2,033 | 2,180 |
| response_ms, non-tool turns | 76 | 1,897 | 2,071 | 1,791 | 2,431 |

### defaults_balanced: 8 takes, 80 caller lines, cut-offs 0 (0 per 100 lines), no reply 0

| Metric (ms) | n | p50 | p90 | min | max |
| --- | --- | --- | --- | --- | --- |
| response_ms | 80 | 1,894 | 2,062 | 1,801 | 2,345 |
| eos_ms | 80 | 1,200 | 1,234 | 1,116 | 1,624 |
| eos_to_final_ms | 80 | 250 | 259 | 75 | 651 |
| commit_ms | 80 | 1,670 | 1,711 | 1,593 | 2,097 |
| commit_to_sound_ms | 80 | 215 | 358 | 198 | 694 |
| end_of_turn_delay | 80 | 500 | 501 | 500 | 684 |
| transcription_delay | 80 | 276 | 291 | 81 | 681 |
| llm_node_ttft | 80 | 128 | 152 | 108 | 676 |
| tts_node_ttfb | 80 | 212 | 312 | 196 | 501 |
| e2e_latency | 80 | 716 | 859 | 700 | 1,195 |
| response_ms, tool turns | 4 | 1,971 | 2,022 | 1,872 | 2,023 |
| response_ms, non-tool turns | 76 | 1,894 | 2,065 | 1,801 | 2,345 |

### tuned: 8 takes, 80 caller lines, cut-offs 10 (12 per 100 lines), no reply 0

| Metric (ms) | n | p50 | p90 | min | max |
| --- | --- | --- | --- | --- | --- |
| response_ms | 80 | 1,098 | 1,231 | 18 | 1,517 |
| eos_ms | 80 | 495 | 527 | 418 | 745 |
| eos_to_final_ms | 80 | 248 | 262 | 86 | 549 |
| commit_ms | 80 | 723 | 788 | 594 | 1,065 |
| commit_to_sound_ms | 80 | 351 | 479 | -671 | 811 |
| end_of_turn_delay | 80 | 276 | 296 | 200 | 578 |
| transcription_delay | 80 | 274 | 295 | 101 | 577 |
| llm_node_ttft | 80 | 124 | 156 | 104 | 202 |
| tts_node_ttfb | 80 | 208 | 240 | 189 | 501 |
| e2e_latency | 80 | 631 | 783 | 464 | 1,042 |
| response_ms, tool turns | 6 | 1,263 | 1,400 | 1,060 | 1,517 |
| response_ms, non-tool turns | 74 | 1,098 | 1,174 | 18 | 1,401 |


## Takes with loop lag <= 50 ms (24 of 24)

### blog: 8 takes, 80 caller lines, cut-offs 0 (0 per 100 lines), no reply 0

| Metric (ms) | n | p50 | p90 | min | max |
| --- | --- | --- | --- | --- | --- |
| response_ms | 80 | 1,898 | 2,101 | 1,791 | 2,431 |
| eos_ms | 80 | 1,193 | 1,235 | 1,114 | 1,585 |
| eos_to_final_ms | 80 | 185 | 252 | 82 | 626 |
| commit_ms | 80 | 1,669 | 1,711 | 1,589 | 2,081 |
| commit_to_sound_ms | 80 | 215 | 411 | 196 | 726 |
| end_of_turn_delay | 80 | 500 | 501 | 500 | 653 |
| transcription_delay | 80 | 206 | 278 | 101 | 651 |
| llm_node_ttft | 80 | 125 | 147 | 104 | 166 |
| tts_node_ttfb | 80 | 213 | 371 | 195 | 724 |
| e2e_latency | 80 | 717 | 912 | 698 | 1,251 |
| response_ms, tool turns | 4 | 2,124 | 2,170 | 2,033 | 2,180 |
| response_ms, non-tool turns | 76 | 1,897 | 2,071 | 1,791 | 2,431 |

### defaults_balanced: 8 takes, 80 caller lines, cut-offs 0 (0 per 100 lines), no reply 0

| Metric (ms) | n | p50 | p90 | min | max |
| --- | --- | --- | --- | --- | --- |
| response_ms | 80 | 1,894 | 2,062 | 1,801 | 2,345 |
| eos_ms | 80 | 1,200 | 1,234 | 1,116 | 1,624 |
| eos_to_final_ms | 80 | 250 | 259 | 75 | 651 |
| commit_ms | 80 | 1,670 | 1,711 | 1,593 | 2,097 |
| commit_to_sound_ms | 80 | 215 | 358 | 198 | 694 |
| end_of_turn_delay | 80 | 500 | 501 | 500 | 684 |
| transcription_delay | 80 | 276 | 291 | 81 | 681 |
| llm_node_ttft | 80 | 128 | 152 | 108 | 676 |
| tts_node_ttfb | 80 | 212 | 312 | 196 | 501 |
| e2e_latency | 80 | 716 | 859 | 700 | 1,195 |
| response_ms, tool turns | 4 | 1,971 | 2,022 | 1,872 | 2,023 |
| response_ms, non-tool turns | 76 | 1,894 | 2,065 | 1,801 | 2,345 |

### tuned: 8 takes, 80 caller lines, cut-offs 10 (12 per 100 lines), no reply 0

| Metric (ms) | n | p50 | p90 | min | max |
| --- | --- | --- | --- | --- | --- |
| response_ms | 80 | 1,098 | 1,231 | 18 | 1,517 |
| eos_ms | 80 | 495 | 527 | 418 | 745 |
| eos_to_final_ms | 80 | 248 | 262 | 86 | 549 |
| commit_ms | 80 | 723 | 788 | 594 | 1,065 |
| commit_to_sound_ms | 80 | 351 | 479 | -671 | 811 |
| end_of_turn_delay | 80 | 276 | 296 | 200 | 578 |
| transcription_delay | 80 | 274 | 295 | 101 | 577 |
| llm_node_ttft | 80 | 124 | 156 | 104 | 202 |
| tts_node_ttfb | 80 | 208 | 240 | 189 | 501 |
| e2e_latency | 80 | 631 | 783 | 464 | 1,042 |
| response_ms, tool turns | 6 | 1,263 | 1,400 | 1,060 | 1,517 |
| response_ms, non-tool turns | 74 | 1,098 | 1,174 | 18 | 1,401 |


## Codemix formatting of Sarvam's finals

| Config | English words in Latin | Numbers as digits | Punctuated finals |
| --- | --- | --- | --- |
| blog | 119/132 | 16/18 | 80/80 |
| defaults_balanced | 120/132 | 18/18 | 80/80 |
| tuned | 120/132 | 16/18 | 80/80 |
