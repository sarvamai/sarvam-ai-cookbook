"""Build the synthetic caller corpus: every script read by every voice, as 16 kHz recordings with exact
line times, plus an 8 kHz copy of each (one resample, as on a phone line).

    python bench/make_corpus.py                  # all scripts x all voices
    python bench/make_corpus.py --only B_delay   # one script
    python bench/make_corpus.py --only D_dispute --voices kabir_hi_conversational   # redo one file

Writes bench/callers/syn/<script>__<voice>.wav|json and bench/callers/syn8k/..., the same layout as
caller.wav: LEAD_S of silence, then each line with GAP_S after it (TAIL_S after the last). Bulbul's own
leading and trailing silence is trimmed from each line, so a line's "end" is its last audible sample;
pauses inside a line (commas) are kept. bench/callers/corpus.json lists every file.
"""
import argparse
import asyncio
import json
import wave
from pathlib import Path

import numpy as np

BENCH = Path(__file__).resolve().parent
ROOT = BENCH.parent
from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")
from livekit import rtc  # noqa: E402
from livekit.agents.utils import http_context  # noqa: E402
from livekit.plugins import sarvam  # noqa: E402

SR = 16000
LEAD_S, GAP_S, TAIL_S = 1.0, 5.0, 4.0
TRIM_LEVEL = 500  # |sample| above this counts as speech when trimming a line's lead and tail

# Conversational Hindi voices; none is the agent's voice (shubh_enhi_banking).
VOICES = [
    "aditya_hi_conversational",  # the October baseline's caller
    "rahul_hi_conversational",
    "kabir_hi_conversational",
    "kavya_hi_conversational",
    "shreya_hi_conversational",
    "roopa_hi_conversational",
]

# Caller side of the EMI-reminder call. Hindi in Devanagari, English in Latin, as callers mix them.
SCRIPTS = {
    # short, cooperative replies: the backchannel-like lines that get split or missed
    "A_cooperative": [
        "हाँ जी, बोल रहा हूँ।",
        "हाँ, बताइए।",
        "अच्छा, कितना amount है?",
        "ठीक है, मैं पाँच तारीख तक pay कर दूँगा।",
        "नहीं, अभी कोई problem नहीं है।",
        "UPI से हो जाएगा ना?",
        "हाँ, link भेज दीजिए।",
        "एक minute, मैं note कर लेता हूँ।",
        "ठीक है, धन्यवाद।",
        "नहीं, बस इतना ही।",
    ],
    # long lines with comma pauses and fillers, amounts and dates: the mid-sentence cut-off cases
    "B_delay": [
        "हाँ जी।",
        "इस बार थोड़ा लेट हो जाएगा, दस नवंबर तक का टाइम चाहिए।",
        "Salary अभी आई नहीं है, मतलब, सात-आठ दिन लगेंगे।",
        "देखिए, मैं पूरा ₹4,257 एक साथ नहीं दे पाऊँगा।",
        "आधा अभी दे दूँ, और बाकी पंद्रह तारीख को?",
        "ठीक है।",
        "Late fee कितनी लगेगी, उम्म, अगर बीस तारीख हो गई तो?",
        "अच्छा, समझ गया।",
        "हाँ, बारह नवंबर final है।",
        "ठीक है, रखता हूँ।",
    ],
    # English-heavy Hinglish
    "C_english": [
        "Hello, yes speaking.",
        "Actually मैं अभी meeting में हूँ, can you call back later?",
        "OK fine, बताइए quickly.",
        "मेरा auto-debit set था, वो fail क्यों हुआ?",
        "Bank account change किया था last month.",
        "Can you send me the payment link on WhatsApp?",
        "और receipt email पर आ जाएगी ना?",
        "Email है rahul dot k at example dot com.",
        "Perfect, thank you so much.",
        "Bye.",
    ],
    # a dispute: hesitation, a spelled-out ID with pauses, short confirmations
    "D_dispute": [
        "जी, कौन बोल रहा है?",
        "अच्छा, Sahaj Finance से।",
        "मेरा EMI तो पिछले हफ्ते ही भर दिया था।",
        "हाँ, तीन तारीख को, Paytm से, transaction ID भी है मेरे पास।",
        "रुकिए, मैं देख के बताता हूँ।",
        "हाँ, ये रहा, T 4 5 8 2 9 1।",
        "नहीं जी, पैसे कट गए हैं account से।",
        "तो आप check करके बताइए, ठीक है?",
        "हाँ हाँ, ठीक है।",
        "नमस्ते।",
    ],
}


def write_wav(path: Path, pcm: np.ndarray, sr: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


def to_8k(pcm: np.ndarray) -> np.ndarray:
    rs = rtc.AudioResampler(SR, 8000, quality=rtc.AudioResamplerQuality.HIGH)
    frames = rs.push(bytearray(pcm.tobytes())) + rs.flush()
    return np.frombuffer(b"".join(bytes(f.data) for f in frames), np.int16)


async def synth_line(tts: sarvam.TTS, text: str) -> np.ndarray:
    frames = [ev.frame async for ev in tts.synthesize(text)]
    pcm = np.frombuffer(bytes(rtc.combine_audio_frames(frames).data), np.int16)
    loud = np.flatnonzero(np.abs(pcm.astype(np.int32)) > TRIM_LEVEL)
    if not len(loud):
        raise RuntimeError(f"silent synthesis: {text}")
    return pcm[loud[0]: loud[-1] + 1]


async def build(script: str, voice: str) -> dict:
    tts = sarvam.TTS(model="bulbul:v4-flash", speaker=voice, target_language_code="hi-IN",
                     speech_sample_rate=SR, output_audio_codec="linear16")
    try:
        lines = SCRIPTS[script]
        pcms = await asyncio.gather(*(synth_line(tts, t) for t in lines))
    finally:
        await tts.aclose()
    parts, segments, t = [np.zeros(int(LEAD_S * SR), np.int16)], [], LEAD_S
    for i, (text, pcm) in enumerate(zip(lines, pcms)):
        segments.append({"text": text, "start": round(t, 3), "end": round(t + len(pcm) / SR, 3)})
        gap = GAP_S if i < len(lines) - 1 else TAIL_S
        parts += [pcm, np.zeros(int(gap * SR), np.int16)]
        t += len(pcm) / SR + gap
    audio = np.concatenate(parts)
    name = f"{script}__{voice}"
    meta = {"script": script, "voice": voice, "source": "bulbul:v4-flash", "segments": segments}
    for sub, pcm, sr in (("syn", audio, SR), ("syn8k", to_8k(audio), 8000)):
        write_wav(BENCH / "callers" / sub / f"{name}.wav", pcm, sr)
        (BENCH / "callers" / sub / f"{name}.json").write_text(
            json.dumps({**meta, "sr": sr, "duration": round(len(pcm) / sr, 3)}, ensure_ascii=False, indent=1),
            encoding="utf-8")
    speech = sum(s["end"] - s["start"] for s in segments)
    return {"name": name, "lines": len(segments), "duration_s": round(len(audio) / SR, 1),
            "speech_s": round(speech, 1)}


async def main(only: list[str] | None, voices: list[str] | None) -> None:
    http_context._new_session_ctx()
    built = []
    for script in only or SCRIPTS:
        for voice in voices or VOICES:
            r = await build(script, voice)
            print(r)
            built.append(r)
    await http_context._close_http_ctx()
    manifest = BENCH / "callers" / "corpus.json"
    old = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else {}
    files = {**old.get("synthetic", {}), **{r["name"]: r for r in built}}
    manifest.write_text(json.dumps({**old, "synthetic": dict(sorted(files.items()))}, indent=1), encoding="utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", nargs="*", choices=sorted(SCRIPTS))
    ap.add_argument("--voices", nargs="*", choices=VOICES, help="rebuild only these voices")
    a = ap.parse_args()
    asyncio.run(main(a.only, a.voices))
