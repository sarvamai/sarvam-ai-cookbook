# Tamil Voice Agent on Pipecat with Tamil Turn Detection (`saaras:v4` → `sarvam-105b` → `bulbul:v4-flash`)

A real-time Tamil voice agent built with [Pipecat](https://docs.pipecat.ai) and Sarvam AI, using an end-of-turn detection model trained on Tamil, so the agent waits when a caller pauses mid-sentence instead of cutting in.

## Why

Pipecat decides when the caller has finished speaking with its Smart Turn v3 model. Tamil is not one of the 23 languages that model was trained on. This recipe points the same analyzer at [`santhosh-005/smart-turn-tamil`](https://huggingface.co/santhosh-005/smart-turn-tamil), a Smart Turn v3 fine-tune on real Tamil telephone calls. It is a one-argument change, with no new services.

On 4,168 held-out clips from Tamil calls, the author reports 70.30% accuracy for Smart Turn v3.2 and 83.71% for the Tamil model. See the notebook for the full table and the training data.

## What This Recipe Covers

1. **Tamil turn detection**: downloads the Tamil model (int8 ONNX, 8.7 MB, runs on CPU) at a pinned revision and passes it to Pipecat's `LocalSmartTurnAnalyzerV3`.
2. **Tamil speech-to-text (`saaras:v4`)**, **replies (`sarvam-105b`)** and **speech (`bulbul:v4-flash`, voice `vijay_ta_narration`)**, configured through Pipecat's `settings=` objects.
3. **Fast replies**: `sarvam-105b` runs with `reasoning_effort="none"`, as this agent uses no tools.
4. A complete `agent.py`, written by the notebook, that runs over Daily or browser WebRTC.

## Prerequisites

- Python 3.11 or higher (the int8 model needs `onnxruntime>=1.24`)
- A Sarvam AI API key ([Sarvam AI Dashboard](https://dashboard.sarvam.ai))

## Setup

```bash
cd examples/tamil_turn_detection
pip install -r requirements.txt
cp .env.example .env
# Edit .env and set SARVAM_API_KEY
```

## Usage

1. Open and run `tamil_turn_detection.ipynb`. It downloads the turn model and writes `agent.py`.
2. Start the agent from a terminal in this directory:

   ```bash
   python agent.py
   ```

3. Open the URL it prints, speak Tamil, and pause mid-sentence: the agent should wait for you to finish.

## Credits

The Tamil turn model and its dataset are by [@santhosh-005](https://github.com/santhosh-005/tamil-eot), trained on data derived from [SPRING-INX Tamil R1](https://arxiv.org/abs/2310.14654) (SPRING Lab, IIT Madras, CC BY 4.0). Model weights are BSD-2-Clause.
