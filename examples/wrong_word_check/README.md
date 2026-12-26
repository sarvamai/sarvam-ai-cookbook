# Hear the Word That Was Really Said (`bulbul:v4-flash` → `saaras:v4`)

Speech-to-text writes the sentence that makes sense. If a learner says "our lizard is very far", the transcript can say "our village is very far". This recipe finds the slip with the same model: it cuts the one word out and listens to it again.

## What This Recipe Covers

1. **Two Kannada clips (`bulbul:v4-flash`)**: one with ಹಳ್ಳಿ (haLLi, village), one with ಹಲ್ಲಿ (halli, lizard) in the same line.
2. **Whole-line transcript with word times (`saaras:v4`)**: `timestamp_granularity="word"` gives the start and the end of each word.
3. **A second listen to the word alone**: the piece goes to Saaras in `verbatim` and in `transcribe` mode.
4. **A verdict that does not blame a right speaker**: a slip needs both listens to agree. If not, the answer is "not sure".

## What to Expect

From three full runs on 26 December 2026, with new clips each time:

| Clip | Whole line said | Word alone | Verdict |
|---|---|---|---|
| `village.wav` | ಹಳ್ಳಿ, 3 of 3 | ಹಳ್ಳಿ in 2, ಹಳ್ಳಿಯಲ್ಲಿ in 1 | ok, ok, not sure |
| `lizard.wav` | ಹಳ್ಳಿ, 3 of 3 | ಹಲ್ಲಿ, 3 of 3 | slip, slip, slip |

This is one word pair and a computer voice. Test with real learners before you give marks.

## Prerequisites

- Python 3.10+
- A Sarvam AI API key ([Sarvam AI Dashboard](https://dashboard.sarvam.ai))

## Setup

```bash
cd examples/wrong_word_check
pip install -r requirements.txt
cp .env.example .env
# Edit .env and set SARVAM_API_KEY
```

## Usage

1. Open and run `wrong_word_check.ipynb`. It needs no microphone.
2. The two clips are saved in `outputs/`.
3. For another pair, change `MEANT`, `NEAR`, `LINE` and the voice.

See the [Sarvam docs](https://docs.sarvam.ai) for all speech-to-text options.
