"""Tests for how examples/Indic Soundbox AI splits text before text-to-speech.

CI installs only requirements-dev.txt, so `requests` and `dotenv` are replaced with
stand-ins while the module loads. No test calls the Sarvam API.
"""
import base64
import importlib.util
import io
import sys
import types
import wave
from pathlib import Path

import pytest

EXAMPLE_DIR = Path(__file__).resolve().parents[1] / "examples" / "Indic Soundbox AI"

HINDI = (
    "आप ताजगी वाले पेय जैसे नींबू पानी बढ़ाकर देख सकते हैं। "
    "दुकान में छोटे ऑफर बोर्ड लगाकर ग्राहकों को नए आइटम्स के बारे में बताइए।"
)


def _load(monkeypatch, name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, module)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def tts(monkeypatch):
    monkeypatch.setitem(sys.modules, "requests", types.ModuleType("requests"))
    dotenv = types.ModuleType("dotenv")
    dotenv.load_dotenv = lambda *args, **kwargs: None
    monkeypatch.setitem(sys.modules, "dotenv", dotenv)
    monkeypatch.setitem(sys.modules, "modules", types.ModuleType("modules"))
    _load(monkeypatch, "modules.credits", EXAMPLE_DIR / "modules" / "credits.py")
    return _load(monkeypatch, "modules.tts", EXAMPLE_DIR / "modules" / "tts.py")


@pytest.fixture
def sent(tts, monkeypatch):
    """Record each text sent to the API and answer with a tiny valid WAV."""
    texts = []

    def fake_call(text, *args, **kwargs):
        texts.append(text)
        with io.BytesIO() as buffer:
            with wave.open(buffer, "wb") as wav:
                wav.setnchannels(1)
                wav.setsampwidth(2)
                wav.setframerate(22050)
                wav.writeframes(b"\0\0" * 100)
            return base64.b64encode(buffer.getvalue()).decode("ascii")

    monkeypatch.setattr(tts, "_call_sarvam_tts", fake_call)
    return texts


@pytest.mark.parametrize("text", ["नमस्ते", HINDI, "Your sales today are one thousand rupees."])
def test_text_within_the_limit_is_sent_whole(tts, sent, text):
    tts.text_to_speech(text, "hi-IN")
    assert sent == [text]


def test_text_exactly_at_the_limit_is_sent_whole(tts, sent):
    text = "क" * tts.TTS_CHARACTER_LIMIT
    tts.text_to_speech(text, "hi-IN")
    assert sent == [text]


def test_long_hindi_text_splits_only_after_a_danda(tts, sent):
    text = " ".join([HINDI] * 30)
    assert len(text) > tts.TTS_CHARACTER_LIMIT
    tts.text_to_speech(text, "hi-IN")
    assert len(sent) > 1
    assert all(chunk.endswith("।") for chunk in sent)
    assert all(len(chunk) <= tts.TTS_CHARACTER_LIMIT for chunk in sent)
    assert " ".join(sent) == text


def test_danda_without_a_following_space_still_ends_a_sentence(tts):
    chunks = tts._chunk_text_boundary_aware("पहला वाक्य।दूसरा लंबा वाक्य यहाँ है।", 20)
    assert chunks[0] == "पहला वाक्य।"


def test_long_english_text_still_splits_after_a_full_stop(tts):
    text = " ".join(["Put up a small offer board."] * 10)
    chunks = tts._chunk_text_boundary_aware(text, 100)
    assert len(chunks) > 1
    assert all(chunk.endswith(".") for chunk in chunks)
    assert " ".join(chunks) == text


def test_sentence_that_exactly_fits_is_not_split(tts):
    chunks = tts._chunk_text_boundary_aware("One two. Next.", 8)
    assert chunks == ["One two.", "Next."]


@pytest.mark.parametrize("mark", [".", "!", "?", "।"])
def test_sentence_ending_at_the_limit_keeps_its_mark(tts, sent, mark):
    first = "word " * 499 + "done" + mark
    assert len(first) == tts.TTS_CHARACTER_LIMIT
    tts.text_to_speech(first + " Next.", "hi-IN")
    assert sent == [first, "Next."]
