# Realtime Speech Dubbing

A Gradio app that listens to a speaker, transcribes with Saaras v4, translates each completed segment with Gemma 4 from Sarvam Token Factory and plays a cloned-voice MP3 in the order it was spoken.

See the [Sarvam API docs](https://docs.sarvam.ai) for the models this recipe calls.

## How it works

The browser streams the microphone to Gradio. Saaras server VAD decides when an utterance ends. Each finished segment is translated, synthesized once with Sarvam voice cloning, and played as a complete MP3. Capture continues while earlier segments are still being translated or spoken.

- Open **Advanced options** to set the voice and reference behavior. **Saved voice ID** lists the workspace voices from [List Voices](https://docs.sarvam.ai/api-reference/voice-cloning/list-voices) and defaults to **None**, which clones each segment from its own speech. Choose a saved voice to reuse it for every segment without sending reference audio.
- **Pause duration** defaults to 1.5 seconds and maps to Saaras `silence_duration_ms=1500` in server VAD mode. **Max chunk duration** defaults to 12.0 seconds, is capped at 15.0 seconds, and clamps only the per-session cloning reference; it does not change Saaras utterance boundaries. It is visible only while **Saved voice ID** is **None**.
- **Remove background noise** defaults to enabled for automatic-reference conversion. Switching it off can slightly lower latency at the cost of reference quality. Saved-voice mode sends no reference audio and omits the background-noise parameter.
- Source defaults to `auto` and accepts the 23 Saaras languages. Target defaults to `en-IN` and is limited to the 12 languages voice cloning supports. Saaras receives Odia as `or-IN`; cloning still uses `od-IN`.
- Gemma keeps the last three successful source and translation pairs as context and returns a fluent interpretation in the target script. Gemma 4 is a general model.
- Synthesis uses one voice source, VAD, the target language, and MP3 output without synthesis duration or pace overrides.
- **Stop** cancels unfinished work and writes one combined WAV of every completed chunk, including chunks that have not played yet. The merge preserves Saaras start alignment and source silence gaps where possible, uses decoded output durations, and never overlaps chunks.
- Each successfully completed VAD segment appends sequence-only stage timestamps and `saaras_finalize_ms`, `pipeline_trigger_ms`, `translation_ms`, and `tts_ms` to `outputs/timings.jsonl`. The JSONL contains no transcript text, API key, or audio payload; no log file is required when no segment completes.

Use headphones and browser echo cancellation so dubbed playback is not picked up by the microphone and transcribed again.

This is a small cookbook demo for one speaker in one browser session.

## Setup

Requirements:

- Python 3.10 or newer
- FFmpeg and ffprobe on `PATH`
- A Sarvam API key from [indus.sarvam.ai](https://indus.sarvam.ai/key-management)
- A browser with microphone access

From the repository root:

```bash
cd examples/Realtime_Speech_Dubbing
python3.10 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

Put your key in `.env`:

```plaintext
SARVAM_API_KEY=<your API key>
```

You can export `SARVAM_API_KEY` in your shell instead. Keep the key out of the UI, browser code, and git.

Start the app from this directory:

```bash
python app.py
```

Open the local URL Gradio prints. The app launches with sharing enabled, so Gradio may also print a public link.

## Usage

1. Choose the source and target languages before starting. The defaults are `auto` and `en-IN`.
2. Open **Advanced options**. Leave **Saved voice ID** on **None** to clone each segment from its own speech, or choose a saved voice. Adjust **Pause duration**, **Max chunk duration**, or **Remove background noise** if needed; all are fixed for the session. **Max chunk duration** hides while a saved voice is selected and returns when the selection is **None**.
3. Press the microphone **Record** control and allow microphone access. That click also satisfies browser autoplay rules.
4. Speak naturally. After each pause, wait for the translated segment to play. The stage, transcript, translation, history, and queue depth update while capture continues.
5. Press **Stop** before changing source, target, voice, pause, chunk, or background-noise settings. Those controls stay disabled during a session. Stop clears pending playback and shows the combined WAV when at least one chunk completed.

## Troubleshooting

**`SARVAM_API_KEY is not set`.** Set it in `.env` or your shell, then restart. The key stays on the server.

**The microphone does not start.** Allow microphone permission for the Gradio origin. Use localhost or HTTPS, and check that another app is not holding the input device.

**There is a transcript but no dubbed audio.** Watch the stage, queue depth, and segment history. A failed segment shows its error and skips playback. Confirm the target is one of the 12 cloning languages.

**A reference is rejected.** Empty, silent, malformed, or very short references fail before the API call. The segment error stays on that segment.

**Audio does not autoplay.** Start with the Record control and check the browser's site sound setting.

**The app hears its own output.** Use headphones and echo cancellation, and lower the speaker volume.

**The queue keeps growing.** Translation and synthesis can run slower than speech on a slow connection. Stop, check segment errors, and retry on a stable network.
