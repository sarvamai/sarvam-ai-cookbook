"""Text and audio helpers for reading each slide aloud with Sarvam's Bulbul TTS.

Nothing here calls the API, so it can be tested without a key or the network.
"""

import re
import struct

TTS_MODEL = "bulbul:v4-flash"

# The text-to-speech REST endpoint accepts up to 2,500 characters per request.
TTS_CHARACTER_LIMIT = 2500

# Bulbul v4 Flash voices are personas named <voice>_<language>_<style>, made for
# one language each. These use the narration style where the language has one.
# Bengali and Gujarati have no narration persona, so they use a conversational one.
NARRATION_SPEAKERS = {
    "en-IN": "simran_en_narration",
    "hi-IN": "simran_hi_narration",
    "ta-IN": "gokul_ta_narration",
    "te-IN": "kavitha_te_narration",
    "bn-IN": "roopa_bn_conversational",
    "kn-IN": "chaitra_kn_narration",
    "mr-IN": "ritu_mr_narration",
    "gu-IN": "pooja_gu_conversational",
}

# A bullet marker at the start of a line: "-", "–", "*", "•" or a number such as "1." or "2)".
_BULLET_MARKER = re.compile(r"^\s*(?:[-–*•]|\d+[.)])\s+")
_SENTENCE_ENDINGS = (".", "!", "?", ":", ";", "।", "॥")


def narration_script(title: str, content: str) -> str:
    """Return the text to read aloud for a slide: the title, then each bullet point.

    Bullet markers are dropped, and a full stop is added to lines that don't end
    a sentence, so the voice pauses between points instead of running them together.
    """
    lines = []
    for line in [title, *content.splitlines()]:
        line = _BULLET_MARKER.sub("", line).strip()
        if not line:
            continue
        if not line.endswith(_SENTENCE_ENDINGS):
            line += "."
        lines.append(line)
    return "\n".join(lines)


def split_for_tts(text: str, limit: int = TTS_CHARACTER_LIMIT) -> list:
    """Split `text` into pieces of at most `limit` characters, one per TTS request.

    Whole lines are put together while they fit. A line longer than `limit` is
    split between words, or mid-word if a single word is longer than `limit`.
    """
    pieces = []
    current = ""
    for line in text.splitlines():
        for part in _wrap(line.strip(), limit):
            joined = f"{current}\n{part}" if current else part
            if len(joined) <= limit:
                current = joined
            else:
                pieces.append(current)
                current = part
    if current:
        pieces.append(current)
    return pieces


def _wrap(line: str, limit: int):
    """Yield `line` in parts of at most `limit` characters, split between words where possible."""
    while len(line) > limit:
        cut = line.rfind(" ", 0, limit + 1)
        if cut <= 0:
            cut = limit
        yield line[:cut]
        line = line[cut:].lstrip()
    if line:
        yield line


def _read_wav(clip: bytes):
    """Return the `fmt ` and `data` chunks of a WAV file.

    Walks the RIFF chunks instead of assuming a 44-byte header, because a WAV file
    can carry other chunks, such as LIST metadata, before its audio data.
    """
    fmt = data = None
    if clip[:4] == b"RIFF" and clip[8:12] == b"WAVE":
        offset = 12
        while offset + 8 <= len(clip):
            chunk_id = clip[offset:offset + 4]
            (size,) = struct.unpack_from("<I", clip, offset + 4)
            body = clip[offset + 8:offset + 8 + size]
            if chunk_id == b"fmt ":
                fmt = body
            elif chunk_id == b"data":
                data = body
            offset += 8 + size + size % 2  # chunks are padded to an even length
    if fmt is None or data is None:
        raise ValueError("Bulbul did not return WAV audio")
    return fmt, data


def join_wav(clips: list) -> bytes:
    """Join WAV clips into one, in order.

    The clips must share a sample rate, channel count and bit depth, which holds
    for clips from requests with the same model and settings.
    """
    if len(clips) == 1:
        return clips[0]

    chunks = [_read_wav(clip) for clip in clips]
    fmt = chunks[0][0]
    if any(other != fmt for other, _ in chunks):
        raise ValueError("The narration clips do not share one audio format")

    data = b"".join(data for _, data in chunks)
    padding = b"\0" * (len(data) % 2)
    return b"".join([
        b"RIFF", struct.pack("<I", 4 + 8 + len(fmt) + 8 + len(data) + len(padding)), b"WAVE",
        b"fmt ", struct.pack("<I", len(fmt)), fmt,
        b"data", struct.pack("<I", len(data)), data, padding,
    ])
