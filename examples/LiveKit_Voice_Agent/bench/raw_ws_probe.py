"""Talk to Sarvam's realtime STT WebSocket directly, with no LiveKit, and log every message it sends.

Plays caller lines from the corpus at real-time pace (20 ms chunks) with silence after each, and
prints each event's time relative to the line's last voiced sample, plus the final transcript text.
Use it to see whether a key gets formatted codemix finals, and how long after end of speech.

    python bench/raw_ws_probe.py --mode codemix --lines 3
"""
import argparse
import asyncio
import hashlib
import json
import sys
import time
import wave
from pathlib import Path

import aiohttp
import numpy as np
from dotenv import dotenv_values

BENCH = Path(__file__).resolve().parent
URL = "wss://api.sarvam.ai/speech-to-text-realtime/ws"


async def probe(key: str, mode: str, caller: str, n_lines: int, silence_ms: int | None) -> list[dict]:
    meta = json.loads((BENCH / "callers" / f"{caller}.json").read_text(encoding="utf-8"))
    with wave.open(str(BENCH / "callers" / f"{caller}.wav")) as w:
        sr = w.getframerate()
        pcm = np.frombuffer(w.readframes(w.getnframes()), np.int16)
    params = {"language_code": "hi-IN", "model": "saaras:v4", "mode": mode, "stream_type": "fast",
              "endpointing": "vad", "encoding": "linear16", "sample_rate": str(sr)}
    if silence_ms:
        params["silence_duration_ms"] = str(silence_ms)
    events: list[dict] = []
    ends: list[float] = []
    async with aiohttp.ClientSession() as http, http.ws_connect(
        URL, params=params, headers={"API-SUBSCRIPTION-KEY": key}, autoping=False
    ) as ws:

        async def recv() -> None:
            async for msg in ws:
                if msg.type != aiohttp.WSMsgType.TEXT:
                    continue
                d = json.loads(msg.data)
                events.append({"t": time.time(), "event": d.get("event") or d.get("type"), "data": d})

        rx = asyncio.create_task(recv())
        chunk = int(sr * 0.02)
        silence = np.zeros(int(sr * 2.0), np.int16)
        t0 = time.time()
        sent = 0
        for s in meta["segments"][:n_lines]:
            line = pcm[int(s["start"] * sr):int(s["end"] * sr)]
            audio = np.concatenate([line, silence])
            for i in range(0, len(audio), chunk):
                await ws.send_bytes(audio[i:i + chunk].tobytes())
                sent += min(chunk, len(audio) - i)
                delay = t0 + sent / sr - time.time()
                if delay > 0:
                    await asyncio.sleep(delay)
            # the line's last voiced sample was sent at t0 + (sent - len(silence)) / sr
            ends.append(t0 + (sent - len(silence)) / sr)
        await asyncio.sleep(1.0)
        await ws.close()
        rx.cancel()

    out = []
    for k, end in enumerate(ends):
        nxt = ends[k + 1] - 0.5 if k + 1 < len(ends) else float("inf")
        for e in events:
            if end - 3 < e["t"] < nxt and e["event"] in ("vad.speech_end", "transcript.final"):
                out.append({"line": k, "event": e["event"], "ms_after_last_word": round((e["t"] - end) * 1000),
                            "text": e["data"].get("text") or e["data"].get("transcript")})
    begin = next((e["data"] for e in events if e["event"] == "session.begin"), None)
    return [{"session.begin": begin}] + out


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--env", default=str(BENCH.parent / ".env"), help=".env holding SARVAM_API_KEY")
    ap.add_argument("--mode", default="codemix")
    ap.add_argument("--caller", default="syn/A_cooperative__shreya_hi_conversational")
    ap.add_argument("--lines", type=int, default=3)
    ap.add_argument("--silence-ms", type=int, default=300)
    a = ap.parse_args()
    key = dotenv_values(a.env).get("SARVAM_API_KEY", "")
    print(f"key sha256[:12]={hashlib.sha256(key.encode()).hexdigest()[:12]} mode={a.mode}")
    for row in asyncio.run(probe(key, a.mode, a.caller, a.lines, a.silence_ms)):
        print(json.dumps(row, ensure_ascii=False))


if __name__ == "__main__":
    main()
