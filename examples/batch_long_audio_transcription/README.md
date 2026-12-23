# Batch Transcription of Long Recordings

`POST /speech-to-text` takes clips up to 30 seconds. Saaras v4 also exposes a
**batch job API** for recordings up to **two hours** each, up to **20 files per
job** — what meetings, lectures, interviews and call-centre archives need.

This recipe runs the whole job: create, upload, start, wait, read results,
download the JSON transcripts.

## Setup

```bash
cp .env.example .env          # then paste your key into .env
pip install -r requirements.txt
```

Put your recordings in `sample_data/`, then run
`batch_long_audio_transcription.ipynb` from top to bottom.

## What the notebook does

1. Finds audio files in `sample_data/` and checks the 20-file limit
2. Creates a job with `saaras:v4` and a mode (`transcribe` by default)
3. Uploads the files to that job
4. Starts it and waits, with a raised timeout for long audio
5. Reads per-file results — a job can succeed overall and still fail on one file
6. Downloads the JSON transcripts into `outputs/`

## Notes

- **Limits:** 20 files per job, two hours per file. Split longer material with
  `ffmpeg` first.
- **Raw PCM:** set `input_audio_codec` (`pcm_s16le`, `pcm_l16`, `pcm_raw`) on the
  job parameters. PCM must be 16 kHz.
- **Failures:** a failed job, or an entry in `results["failed"]`, carries an
  `error_message` from the API. Read it before retrying.
- **Cost:** batch transcription is asynchronous and billed by audio length, so an
  hour of audio is neither instant nor free.

## Files

| File | Purpose |
| --- | --- |
| `batch_long_audio_transcription.ipynb` | the recipe |
| `requirements.txt` | pinned dependencies |
| `.env.example` | placeholder for `SARVAM_API_KEY` |
| `sample_data/` | put your audio here (not committed) |
| `outputs/` | downloaded transcripts (not committed) |

## References

- [Batch speech-to-text guide](https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/batch-api)
- [Sarvam authentication](https://docs.sarvam.ai/api-reference-docs/authentication)
