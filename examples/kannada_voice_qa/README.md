# Kannada Voice Q&A (`saaras:v4` → `sarvam-105b` → `bulbul:v3`)

End-to-end Kannada voice question-answering pipeline using Sarvam AI's Speech-to-Text (`saaras:v4`), LLM (`sarvam-105b`), and Text-to-Speech (`bulbul:v3`) APIs.

## What This Recipe Covers

1. **Phone Audio Conversion (`M4A` → 16 kHz Mono `WAV`)**: Converts mobile recordings (`.m4a`) to 16 kHz, 16-bit mono WAV before sending to STT.
2. **Kannada Speech-to-Text (`saaras:v4`)**: Transcribes spoken Kannada (`kn-IN`) audio.
3. **Kannada Q&A (`sarvam-105b`)**: Generates a helpful response in Kannada.
4. **Long-Answer Chunking & Safe WAV Concatenation (`bulbul:v3`)**: Splits long Kannada responses on `।` (and sentence boundaries) to stay within TTS limits, then concatenates the returned WAV audio using Python's `wave` module (avoiding hardcoded 44-byte header slicing, since WAV headers may contain extra metadata chunks).

## Prerequisites

- Python 3.9+
- `ffmpeg` installed and available on `PATH` (required by `pydub` to decode `.m4a` files)
- A Sarvam AI API key ([Sarvam AI Documentation](https://docs.sarvam.ai))

## Setup

```bash
cd examples/kannada_voice_qa
pip install -r requirements.txt
cp .env.example .env
# Edit .env and set SARVAM_API_KEY
```

## Usage

1. Place a Kannada `.m4a` or `.wav` recording in `sample_data/` (for example, `sample_data/question.m4a`).
2. Open and run `kannada_voice_qa.ipynb`.
3. The synthesized Kannada audio response is saved to `outputs/answer_kn.wav`.
