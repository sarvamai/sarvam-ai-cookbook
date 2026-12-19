"""Languages, voices and text and audio helpers for narrating the song with Sarvam's Bulbul.

Nothing here calls the API, so it can be tested without a key or the network.
"""

import io
import re
import wave

# Languages the song can be written and narrated in, with the names used in the prompt.
# Bulbul v4 Flash has no voices for Malayalam or Odia yet, so they are not offered.
SONG_LANGUAGES = {
    "en-IN": "English",
    "bn-IN": "Bengali",
    "gu-IN": "Gujarati",
    "hi-IN": "Hindi",
    "kn-IN": "Kannada",
    "mr-IN": "Marathi",
    "pa-IN": "Punjabi",
    "ta-IN": "Tamil",
    "te-IN": "Telugu",
}
DEFAULT_LANGUAGE = "en-IN"

TTS_MODEL = "bulbul:v4-flash"

# The text-to-speech REST endpoint accepts up to 2,500 characters per request.
TTS_CHARACTER_LIMIT = 2500

# Bulbul v4 Flash voices are personas named <voice>_<language>_<style>, made for
# one language each. These use a lively style (social, ads) where the language
# has one, and a conversational style otherwise.
NARRATION_SPEAKERS = {
    "en-IN": "sunny_en_social",
    "bn-IN": "roopa_bn_conversational",
    "gu-IN": "pooja_gu_conversational",
    "hi-IN": "simran_hi_social_excited",
    "kn-IN": "chaitra_kn_conversation",
    "mr-IN": "ishita_mr_conversational",
    "pa-IN": "anand_pa_conversation",
    "ta-IN": "aravind_ta_ads",
    "te-IN": "pooja_te_conversation",
}

# Markdown the model may put around the song's lines: a heading, quote, bullet or
# number at the start of a line, and bold, italic or code markers anywhere.
_LINE_MARKER = re.compile(r"^\s*(?:#+|>|[-*•]|\d+[.)])\s+")
_EMPHASIS = re.compile(r"\*+|_{2,}|`+")
_LINE_ENDINGS = (".", ",", "!", "?", ":", ";", "…", "।", "॥")


def narration_text(song: str) -> str:
    """Return the text Bulbul should read for `song`: its lines, without Markdown.

    A full stop is added to lines that don't end with punctuation, so the voice
    pauses at the end of each line instead of running them together.
    """
    lines = []
    for line in song.splitlines():
        line = _EMPHASIS.sub("", _LINE_MARKER.sub("", line)).strip()
        if not line:
            continue
        if not line.endswith(_LINE_ENDINGS):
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


def join_wav(clips: list) -> bytes:
    """Join WAV clips into one, in order.

    The clips must share a sample rate, channel count and sample width, which
    holds for clips from requests with the same model and speaker.
    """
    if len(clips) == 1:
        return clips[0]

    params = None
    frames = []
    for clip in clips:
        try:
            with wave.open(io.BytesIO(clip)) as reader:
                clip_params = (reader.getnchannels(), reader.getsampwidth(), reader.getframerate())
                frames.append(reader.readframes(reader.getnframes()))
        except (EOFError, wave.Error) as error:
            raise ValueError("Bulbul did not return WAV audio") from error
        if params is None:
            params = clip_params
        elif clip_params != params:
            raise ValueError("The narration clips do not share one audio format")

    joined = io.BytesIO()
    with wave.open(joined, "wb") as writer:
        writer.setnchannels(params[0])
        writer.setsampwidth(params[1])
        writer.setframerate(params[2])
        writer.writeframes(b"".join(frames))
    return joined.getvalue()
