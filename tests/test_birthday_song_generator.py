"""Tests for the song language and narration in examples/Birthday_Song_Generator.

The text and WAV helpers only need the standard library. The route tests import
the FastAPI app, so they need the example's requirements and httpx
(pip install -r examples/Birthday_Song_Generator/backend/requirements.txt httpx).
They are skipped otherwise, e.g. in CI, which installs only requirements-dev.txt.
"""
import base64
import importlib.util
import io
import json
import sys
import wave
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1] / "examples" / "Birthday_Song_Generator" / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from song_narration import (
    DEFAULT_LANGUAGE,
    NARRATION_SPEAKERS,
    SONG_LANGUAGES,
    TTS_CHARACTER_LIMIT,
    TTS_MODEL,
    join_wav,
    narration_text,
    split_for_tts,
)

ANSWERS = ["Riya, 25", "yellow", "napping", "Kabir", "chai", "Goa", "a cake fight",
           "hums all day", "Snoozy", "dancing badly"]


def make_wav(frames: bytes, rate: int = 22050) -> bytes:
    """A mono 16-bit WAV clip, the format Bulbul returns by default."""
    clip = io.BytesIO()
    with wave.open(clip, "wb") as writer:
        writer.setnchannels(1)
        writer.setsampwidth(2)
        writer.setframerate(rate)
        writer.writeframes(frames)
    return clip.getvalue()


def read_wav(clip: bytes):
    with wave.open(io.BytesIO(clip)) as reader:
        params = (reader.getnchannels(), reader.getsampwidth(), reader.getframerate())
        return params, reader.readframes(reader.getnframes())


def test_every_language_has_a_voice_made_for_it():
    assert DEFAULT_LANGUAGE in SONG_LANGUAGES
    assert NARRATION_SPEAKERS.keys() == SONG_LANGUAGES.keys()
    # v4 Flash personas are named <voice>_<language>_<style> and speak only that language.
    for code, speaker in NARRATION_SPEAKERS.items():
        assert speaker.split("_")[1] == code.split("-")[0]


def test_narration_text_drops_markdown_and_ends_each_line():
    song = (
        "**Happy birthday, Riya!**\n"
        "\n"
        "1. Riya naps on the *sofa* all day\n"
        "- Her chai goes cold, come what may,\n"
        "## `Snoozy` is her name\n"
    )

    assert narration_text(song) == (
        "Happy birthday, Riya!\n"
        "Riya naps on the sofa all day.\n"
        "Her chai goes cold, come what may,\n"
        "Snoozy is her name."
    )


def test_narration_text_keeps_indic_punctuation():
    song = "रिया का जन्मदिन है।\nचाय ठंडी हो गई"

    assert narration_text(song) == "रिया का जन्मदिन है।\nचाय ठंडी हो गई."


def test_short_song_is_read_in_one_request():
    text = narration_text("Happy birthday Riya\nYou nap all day")

    assert split_for_tts(text) == [text]


def test_long_song_is_split_between_lines():
    lines = [f"Line {n} " + "la " * 300 for n in range(4)]
    pieces = split_for_tts("\n".join(lines))

    assert len(pieces) > 1
    assert all(len(piece) <= TTS_CHARACTER_LIMIT for piece in pieces)
    assert "\n".join(pieces).splitlines() == [line.strip() for line in lines]


def test_line_longer_than_the_limit_is_split_between_words():
    pieces = split_for_tts("happy birthday " * 10, limit=40)

    assert all(len(piece) <= 40 for piece in pieces)
    assert " ".join(pieces).split() == ["happy", "birthday"] * 10


def test_word_longer_than_the_limit_is_split():
    assert split_for_tts("a" * 25, limit=10) == ["a" * 10, "a" * 10, "a" * 5]


def test_song_without_words_has_nothing_to_read():
    assert split_for_tts(narration_text("**\n\n- \n")) == []


def test_join_wav_appends_the_audio_in_order():
    joined = join_wav([make_wav(b"\x01\x00" * 3), make_wav(b"\x02\x00" * 2)])

    assert read_wav(joined) == ((1, 2, 22050), b"\x01\x00" * 3 + b"\x02\x00" * 2)


def test_join_wav_returns_a_single_clip_unchanged():
    clip = make_wav(b"\x01\x00")

    assert join_wav([clip]) is clip


def test_join_wav_rejects_clips_in_different_formats():
    with pytest.raises(ValueError, match="audio format"):
        join_wav([make_wav(b"\x01\x00"), make_wav(b"\x01\x00", rate=24000)])


def test_join_wav_rejects_audio_that_is_not_wav():
    with pytest.raises(ValueError, match="WAV"):
        join_wav([make_wav(b"\x01\x00"), b"ID3 not a wav file"])


@pytest.fixture
def example(monkeypatch):
    """The example's FastAPI module, with its requests to the Sarvam API faked.

    Each request is recorded in `calls` and answered with the next (status, body)
    pair in `replies`, or with an empty 200 reply when `replies` is empty.
    """
    for module in ("dotenv", "fastapi", "httpx", "jinja2", "requests"):
        pytest.importorskip(module)
    import requests
    from fastapi.testclient import TestClient

    monkeypatch.setenv("SARVAM_API_KEY", "test-key")
    spec = importlib.util.spec_from_file_location("birthday_song_main", BACKEND_DIR / "main.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    calls = []
    replies = []

    def post(url, **kwargs):
        calls.append({"url": url, **kwargs})
        status, body = replies.pop(0) if replies else (200, {})
        response = requests.Response()
        response.status_code = status
        response.url = url
        response._content = body if isinstance(body, bytes) else json.dumps(body).encode()
        return response

    monkeypatch.setattr(module.requests, "post", post)
    module.calls = calls
    module.replies = replies
    module.client = TestClient(module.app)
    return module


def song_reply(content):
    return 200, {"choices": [{"message": {"content": content}}]}


def tts_reply(clip):
    return 200, {"request_id": "test", "audios": [base64.b64encode(clip).decode()]}


def test_page_offers_every_language(example):
    page = example.client.get("/").text

    for code, name in SONG_LANGUAGES.items():
        assert f'<option value="{code}">{name}</option>' in page


def test_song_is_written_in_the_chosen_language(example):
    example.replies.append(song_reply("ரியா பிறந்தநாள்"))
    response = example.client.post("/generate-song", json={"answers": ANSWERS, "language": "ta-IN"})

    assert response.json() == {"quotes": "ரியா பிறந்தநாள்"}
    prompt = example.calls[0]["json"]["messages"][0]["content"]
    assert "birthday song in simple Tamil." in prompt
    assert "Tamil's native script" in prompt


def test_song_is_in_english_when_no_language_is_given(example):
    example.replies.append(song_reply("Happy birthday Riya"))
    response = example.client.post("/generate-song", json={"answers": ANSWERS})

    assert response.json() == {"quotes": "Happy birthday Riya"}
    prompt = example.calls[0]["json"]["messages"][0]["content"]
    assert "birthday song in simple English." in prompt
    assert "native script" not in prompt


@pytest.mark.parametrize("route, body", [
    ("/generate-song", {"answers": ANSWERS, "language": "ml-IN"}),
    ("/narrate-song", {"song": "Happy birthday", "language": "xx-IN"}),
    ("/narrate-song", {"song": "Happy birthday"}),
])
def test_unsupported_or_missing_language_is_rejected(example, route, body):
    assert example.client.post(route, json=body).status_code == 422
    assert example.calls == []


def test_empty_song_is_an_error_not_a_song(example):
    # Otherwise the page would show, and narrate, the error message as the song.
    example.replies.append(song_reply(None))
    response = example.client.post("/generate-song", json={"answers": ANSWERS})

    assert response.status_code == 502
    assert "came back empty" in response.json()["detail"]


def test_song_is_narrated_with_the_language_voice(example):
    clip = make_wav(b"\x01\x00" * 4)
    example.replies.append(tts_reply(clip))
    song = "**रिया का जन्मदिन**\nचाय ठंडी हो गई"
    response = example.client.post("/narrate-song", json={"song": song, "language": "hi-IN"})

    assert response.status_code == 200
    assert response.headers["content-type"] == "audio/wav"
    assert response.content == clip
    [call] = example.calls
    assert call["url"] == "https://api.sarvam.ai/text-to-speech"
    assert call["headers"] == {"api-subscription-key": "test-key"}
    assert call["json"] == {
        "text": "रिया का जन्मदिन.\nचाय ठंडी हो गई.",
        "language_code": "hi-IN",
        "model": TTS_MODEL,
        "speaker": "simran_hi_social_excited",
    }


def test_long_song_is_narrated_in_several_requests_and_joined(example):
    example.replies.extend([tts_reply(make_wav(b"\x01\x00")), tts_reply(make_wav(b"\x02\x00"))])
    song = "\n".join(["la " * 500] * 2)
    response = example.client.post("/narrate-song", json={"song": song, "language": "en-IN"})

    assert len(example.calls) == 2
    assert all(len(call["json"]["text"]) <= TTS_CHARACTER_LIMIT for call in example.calls)
    assert read_wav(response.content) == ((1, 2, 22050), b"\x01\x00\x02\x00")


def test_narration_without_credits_is_402(example):
    example.replies.append((402, {"error": {"message": "Insufficient credits"}}))
    response = example.client.post("/narrate-song", json={"song": "Happy birthday", "language": "en-IN"})

    assert response.status_code == 402
    assert "credits are exhausted" in response.json()["detail"]


def test_failed_narration_is_502(example):
    example.replies.append((500, {"error": {"message": "Internal error"}}))
    response = example.client.post("/narrate-song", json={"song": "Happy birthday", "language": "en-IN"})

    assert response.status_code == 502
    assert "Sarvam API request failed" in response.json()["detail"]


def test_narration_without_audio_is_502(example):
    example.replies.append((200, {"request_id": "test", "audios": []}))
    response = example.client.post("/narrate-song", json={"song": "Happy birthday", "language": "en-IN"})

    assert response.status_code == 502
    assert "no audio" in response.json()["detail"]


def test_song_without_words_is_not_sent_to_bulbul(example):
    response = example.client.post("/narrate-song", json={"song": "**\n- ", "language": "en-IN"})

    assert response.status_code == 400
    assert example.calls == []


def test_song_longer_than_the_cap_is_rejected(example):
    song = "a" * (example.MAX_SONG_CHARACTERS + 1)
    response = example.client.post("/narrate-song", json={"song": song, "language": "en-IN"})

    assert response.status_code == 422
    assert example.calls == []


def test_narration_needs_an_api_key(example):
    example.SARVAM_API_KEY = None
    response = example.client.post("/narrate-song", json={"song": "Happy birthday", "language": "en-IN"})

    assert response.status_code == 500
    assert example.calls == []


def test_reply_that_is_not_json_is_502(example):
    example.replies.append((200, b"<html>Bad gateway</html>"))
    response = example.client.post("/narrate-song", json={"song": "Happy birthday", "language": "en-IN"})

    assert response.status_code == 502
