# Marathi Notice & Circular Explainer (`saaras:v4` → `sarvam-105b` → `sarvam-translate:v1` → `bulbul:v4-flash`)

Turns dense college, civic, or society notices (typed text **or** a spoken voice note) into plain-Marathi action items, an optional English shareable summary, and a spoken Marathi audio brief.

## What This Recipe Covers

1. **Flexible Notice Input (`saaras:v4`)**: Reads UTF-8 text from `sample_data/notice.txt`, **or** transcribes a Marathi / code-mixed voice note (`sample_data/notice.m4a` or `sample_data/notice.wav`, auto-converted to 16 kHz mono WAV) using `saaras:v4` (`mr-IN`). Falls back to a sample Maharashtra college circular so you can run the notebook right away.
2. **Plain-Marathi Structured Extraction (`sarvam-105b`)**: Rewrites formal notice wording into simple everyday Marathi JSON (`title`, `summary`, `key_dates`, `action_items`, `documents_needed`, `contact_or_office`), keeping dates, fees, room numbers, and acronyms intact.
3. **Optional English Share Summary (`sarvam-translate:v1`)**: Translates the plain-Marathi brief into English (`mr-IN` → `en-IN`) using `sarvam-translate:v1`, sent as whole lines so amounts, emails and the layout stay intact, for sharing with non-Marathi classmates or family.
4. **Spoken Marathi Audio Brief (`bulbul:v4-flash`)**: Splits Marathi text cleanly on Devanagari danda (`।` / `॥`) and sentence boundaries (never breaking a word or vowel sign), synthesizes speech with `bulbul:v4-flash` (`mr-IN`, `mrunal_mr_narration`, `enable_preprocessing=True`), and concatenates returned WAVs safely with Python's `wave` module.

## Prerequisites

- Python 3.9+
- `ffmpeg` installed and on `PATH` (only needed when transcribing `.m4a` audio via `pydub`)
- A Sarvam AI API key ([Sarvam AI Documentation](https://docs.sarvam.ai))

## Setup

```bash
cd examples/marathi_notice_explainer
pip install -r requirements.txt
cp .env.example .env
# Edit .env and set SARVAM_API_KEY
```

## Usage

1. *(Optional)* Place your own notice at `sample_data/notice.txt` (UTF-8), or a Marathi voice note at `sample_data/notice.m4a` / `sample_data/notice.wav`. If no file is present, the notebook uses a built-in sample circular.
2. Open and run `marathi_notice_explainer.ipynb`.
3. Outputs saved to `outputs/`:
   - `outputs/notice_summary_mr.json` — structured plain-Marathi summary and action items
   - `outputs/notice_summary_en.txt` — optional English translation for sharing
   - `outputs/notice_brief_mr.wav` — spoken Marathi audio announcement

### Other Marathi `bulbul:v4-flash` Voice Options

Swap `TTS_SPEAKER` in Step 4 to try other Marathi narration/conversational voices, such as:
- `mrunal_mr_narration` *(default)*
- `soham_mr_narration`
- `neha_mr_narration`
- `ritu_mr_narration`
- `ishita_mr_conversational`
- `nilesh_mr_conversation`
