# Meeting Brief Pipeline

Long recording in, narrated brief out — three Sarvam APIs chained:

1. **Saaras v4 batch job** transcribes a recording up to two hours long
2. **Sarvam-105B** turns the transcript into a four-section brief
3. **Bulbul v4-flash** narrates that brief as audio

The point is the shape of the output a team actually wants after a call: a
transcript you can search, a summary you can read, and a brief you can listen to.

## Setup

```bash
cp .env.example .env          # paste your key into .env
pip install -r requirements.txt
```

Drop a recording into `sample_data/`, then run `meeting_brief_pipeline.ipynb` top
to bottom.

## What it produces

| File in `outputs/` | What it is |
| --- | --- |
| `*.json` | one transcript per input recording |
| `meeting_brief.wav` | the narrated brief |

## Notes

- **Length:** the transcript is truncated to 24,000 characters before summarising.
  For a very long meeting, summarise in chunks and merge.
- **Accuracy:** the brief is only as good as the transcript — check
  `results["failed"]` before trusting it, because a silently missing file changes
  the summary.
- **Language:** narration is `en-IN`. Pass the transcript's language code to
  `target_language_code` to keep the brief in the original language.
- **Cost:** three billed calls — batch transcription, one chat completion, one TTS.

## References

- [Batch speech-to-text](https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/batch-api)
- [Chat completions](https://docs.sarvam.ai)
- [Text to speech](https://docs.sarvam.ai)
