
## All takes

### blog: 8 takes, 80 caller lines, cut-offs 0 (0 per 100 lines), no reply 0

| Metric (ms) | n | p50 | p90 | min | max |
| --- | --- | --- | --- | --- | --- |
| response_ms | 80 | 1,809 | 1,884 | 1,609 | 2,199 |
| eos_ms | 80 | 1,215 | 1,241 | 1,071 | 1,613 |
| eos_to_final_ms | 80 | 176 | 260 | 21 | 474 |
| commit_ms | 80 | 1,687 | 1,728 | 1,506 | 2,083 |
| commit_to_sound_ms | 80 | 117 | 169 | 92 | 330 |
| end_of_turn_delay | 80 | 499 | 512 | 473 | 524 |
| transcription_delay | 80 | 209 | 300 | 47 | 514 |
| llm_node_ttft | 80 | 146 | 204 | 94 | 306 |
| tts_node_ttfb | 80 | 112 | 144 | 91 | 222 |
| e2e_latency | 80 | 620 | 677 | 567 | 899 |
| response_ms, tool turns | 5 | 1,847 | 1,957 | 1,765 | 2,005 |
| response_ms, non-tool turns | 75 | 1,809 | 1,871 | 1,609 | 2,199 |

### defaults_balanced: 8 takes, 80 caller lines, cut-offs 0 (0 per 100 lines), no reply 0

| Metric (ms) | n | p50 | p90 | min | max |
| --- | --- | --- | --- | --- | --- |
| response_ms | 80 | 1,785 | 1,877 | 1,678 | 1,979 |
| eos_ms | 80 | 1,205 | 1,243 | 1,092 | 1,359 |
| eos_to_final_ms | 80 | 246 | 273 | 78 | 303 |
| commit_ms | 80 | 1,667 | 1,726 | 1,570 | 1,835 |
| commit_to_sound_ms | 80 | 117 | 145 | 98 | 283 |
| end_of_turn_delay | 80 | 492 | 511 | 474 | 519 |
| transcription_delay | 80 | 271 | 313 | 101 | 355 |
| llm_node_ttft | 80 | 142 | 180 | 111 | 267 |
| tts_node_ttfb | 80 | 108 | 133 | 94 | 167 |
| e2e_latency | 80 | 613 | 640 | 579 | 781 |
| response_ms, tool turns | 5 | 1,909 | 1,954 | 1,744 | 1,979 |
| response_ms, non-tool turns | 75 | 1,783 | 1,849 | 1,678 | 1,959 |

### tuned: 8 takes, 80 caller lines, cut-offs 7 (9 per 100 lines), no reply 0

| Metric (ms) | n | p50 | p90 | min | max |
| --- | --- | --- | --- | --- | --- |
| response_ms | 80 | 1,036 | 1,318 | 118 | 2,539 |
| eos_ms | 80 | 508 | 551 | 342 | 764 |
| eos_to_final_ms | 80 | 234 | 276 | 1 | 639 |
| commit_ms | 80 | 751 | 840 | 508 | 1,142 |
| commit_to_sound_ms | 80 | 267 | 464 | -520 | 1,709 |
| end_of_turn_delay | 80 | 266 | 321 | 183 | 663 |
| transcription_delay | 80 | 264 | 317 | 48 | 658 |
| llm_node_ttft | 80 | 148 | 208 | 116 | 1,639 |
| tts_node_ttfb | 80 | 108 | 142 | 92 | 307 |
| e2e_latency | 79 | 564 | 797 | 347 | 2,096 |
| response_ms, tool turns | 4 | 1,245 | 1,626 | 996 | 1,715 |
| response_ms, non-tool turns | 76 | 1,032 | 1,233 | 118 | 2,539 |


## Takes with loop lag <= 50 ms (8 of 24)

### blog: 2 takes, 20 caller lines, cut-offs 0 (0 per 100 lines), no reply 0

| Metric (ms) | n | p50 | p90 | min | max |
| --- | --- | --- | --- | --- | --- |
| response_ms | 20 | 1,765 | 1,811 | 1,609 | 1,822 |
| eos_ms | 20 | 1,193 | 1,223 | 1,071 | 1,265 |
| eos_to_final_ms | 20 | 247 | 278 | 85 | 292 |
| commit_ms | 20 | 1,653 | 1,697 | 1,506 | 1,709 |
| commit_to_sound_ms | 20 | 107 | 127 | 92 | 132 |
| end_of_turn_delay | 20 | 489 | 506 | 474 | 508 |
| transcription_delay | 20 | 278 | 315 | 90 | 333 |
| llm_node_ttft | 20 | 133 | 188 | 113 | 271 |
| tts_node_ttfb | 20 | 104 | 122 | 91 | 128 |
| e2e_latency | 20 | 603 | 622 | 567 | 639 |
| response_ms, tool turns | 1 | 1,765 | 1,765 | 1,765 | 1,765 |
| response_ms, non-tool turns | 19 | 1,765 | 1,811 | 1,609 | 1,822 |

### defaults_balanced: 4 takes, 40 caller lines, cut-offs 0 (0 per 100 lines), no reply 0

| Metric (ms) | n | p50 | p90 | min | max |
| --- | --- | --- | --- | --- | --- |
| response_ms | 40 | 1,756 | 1,805 | 1,678 | 1,917 |
| eos_ms | 40 | 1,191 | 1,218 | 1,092 | 1,247 |
| eos_to_final_ms | 40 | 251 | 267 | 96 | 298 |
| commit_ms | 40 | 1,646 | 1,680 | 1,570 | 1,711 |
| commit_to_sound_ms | 40 | 108 | 128 | 99 | 270 |
| end_of_turn_delay | 40 | 489 | 506 | 474 | 517 |
| transcription_delay | 40 | 286 | 311 | 128 | 355 |
| llm_node_ttft | 40 | 138 | 170 | 111 | 179 |
| tts_node_ttfb | 40 | 103 | 120 | 95 | 133 |
| e2e_latency | 40 | 606 | 623 | 579 | 760 |
| response_ms, tool turns | 3 | 1,909 | 1,915 | 1,744 | 1,917 |
| response_ms, non-tool turns | 37 | 1,756 | 1,789 | 1,678 | 1,819 |

### tuned: 2 takes, 20 caller lines, cut-offs 3 (15 per 100 lines), no reply 0

| Metric (ms) | n | p50 | p90 | min | max |
| --- | --- | --- | --- | --- | --- |
| response_ms | 20 | 986 | 1,175 | 118 | 1,312 |
| eos_ms | 20 | 492 | 534 | 342 | 569 |
| eos_to_final_ms | 20 | 201 | 264 | 1 | 272 |
| commit_ms | 20 | 711 | 797 | 508 | 845 |
| commit_to_sound_ms | 20 | 252 | 464 | -520 | 537 |
| end_of_turn_delay | 20 | 249 | 305 | 194 | 313 |
| transcription_delay | 20 | 248 | 301 | 48 | 311 |
| llm_node_ttft | 20 | 137 | 208 | 116 | 264 |
| tts_node_ttfb | 20 | 102 | 120 | 92 | 307 |
| e2e_latency | 19 | 518 | 679 | 347 | 856 |
| response_ms, tool turns | 0 | – | – | – | – |
| response_ms, non-tool turns | 20 | 986 | 1,175 | 118 | 1,312 |


## Codemix formatting of Sarvam's finals

| Config | English words in Latin | Numbers as digits | Punctuated finals |
| --- | --- | --- | --- |
| blog | 120/132 | 18/18 | 80/80 |
| defaults_balanced | 120/132 | 18/18 | 80/80 |
| tuned | 120/132 | 18/18 | 80/80 |
