"""Tests for the slide narration in examples/AI_Presentation_Architect.

The narration text and WAV helpers only need the standard library. The tests
that build a .pptx need python-pptx, and the app test also needs Streamlit
(pip install -r examples/AI_Presentation_Architect/requirements.txt). They are
skipped otherwise, e.g. in CI, which installs only requirements-dev.txt.
"""
import ast
import base64
import io
import struct
import sys
import wave
import zipfile
from pathlib import Path
from types import SimpleNamespace
from typing import get_args

import pytest

EXAMPLE_DIR = Path(__file__).resolve().parents[1] / "examples" / "AI_Presentation_Architect"
sys.path.insert(0, str(EXAMPLE_DIR))

from narration import (
    NARRATION_SPEAKERS,
    TTS_CHARACTER_LIMIT,
    TTS_MODEL,
    join_wav,
    narration_script,
    split_for_tts,
)

NAMESPACES = {
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    "p14": "http://schemas.microsoft.com/office/powerpoint/2010/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
}
AUDIO_RELATIONSHIP = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/audio"
MEDIA_RELATIONSHIP = "http://schemas.microsoft.com/office/2007/relationships/media"


def make_wav(samples: bytes, rate: int = 22050) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(rate)
        audio.writeframes(samples)
    return buffer.getvalue()


def read_wav(clip: bytes):
    with wave.open(io.BytesIO(clip)) as audio:
        return audio.getframerate(), audio.readframes(audio.getnframes())


def app_languages() -> dict:
    """SUPPORTED_LANGUAGES from app.py, read without running the Streamlit app."""
    tree = ast.parse((EXAMPLE_DIR / "app.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", None) == "SUPPORTED_LANGUAGES":
            return ast.literal_eval(node.value)
    raise AssertionError("SUPPORTED_LANGUAGES not found in app.py")


def test_narration_reads_the_title_then_each_point():
    content = "- Clean and renewable\n* Lowers electricity bills\n• Fits on rooftops\n– Quiet\n1. Needs sunlight"

    assert narration_script("Solar Energy", content) == (
        "Solar Energy.\nClean and renewable.\nLowers electricity bills.\nFits on rooftops.\nQuiet.\nNeeds sunlight."
    )


def test_narration_keeps_existing_sentence_endings():
    content = "- यह स्वच्छ ऊर्जा है।\n२) बिजली का बिल कम करती है"

    assert narration_script("सौर ऊर्जा क्या है?", content) == (
        "सौर ऊर्जा क्या है?\nयह स्वच्छ ऊर्जा है।\nबिजली का बिल कम करती है."
    )


def test_narration_skips_blank_lines_and_keeps_numbers_in_text():
    content = "\n- 2.5 million homes use solar\n\n3) Prices fell 10% in 2024\n"

    assert narration_script("Growth", content) == (
        "Growth.\n2.5 million homes use solar.\nPrices fell 10% in 2024."
    )


def test_short_narration_is_one_request():
    assert split_for_tts("Solar Energy.\nClean and renewable.") == ["Solar Energy.\nClean and renewable."]
    assert split_for_tts("") == []


def test_long_narration_is_split_between_lines():
    lines = ["a" * 1000, "b" * 1000, "c" * 1000]

    assert split_for_tts("\n".join(lines)) == ["\n".join(lines[:2]), lines[2]]


def test_line_longer_than_the_limit_is_split_between_words():
    assert split_for_tts("one two three\nfour", limit=9) == ["one two", "three", "four"]

    line = "word " * 1000
    pieces = split_for_tts(line)
    assert all(len(piece) <= TTS_CHARACTER_LIMIT for piece in pieces)
    assert " ".join(pieces).split() == line.split()


def test_word_longer_than_the_limit_is_cut():
    assert split_for_tts("x" * 6000) == ["x" * 2500, "x" * 2500, "x" * 1000]


def test_one_clip_is_returned_as_it_is():
    clip = make_wav(b"\x01\x00\x02\x00")

    assert join_wav([clip]) == clip


def test_clips_are_joined_in_order():
    first, second = make_wav(b"\x01\x00\x02\x00"), make_wav(b"\x03\x00")

    assert read_wav(join_wav([first, second])) == (22050, b"\x01\x00\x02\x00\x03\x00")


def test_chunks_before_the_audio_data_are_skipped():
    clip = make_wav(b"\x03\x00")
    data_start = clip.index(b"data")
    metadata = b"LIST" + struct.pack("<I", 5) + b"INFO!" + b"\0"  # odd size, padded
    with_metadata = clip[:data_start] + metadata + clip[data_start:]
    with_metadata = with_metadata[:4] + struct.pack("<I", len(with_metadata) - 8) + with_metadata[8:]

    assert read_wav(join_wav([make_wav(b"\x01\x00"), with_metadata])) == (22050, b"\x01\x00\x03\x00")


def test_clips_with_different_formats_are_not_joined():
    with pytest.raises(ValueError, match="audio format"):
        join_wav([make_wav(b"\x01\x00"), make_wav(b"\x01\x00", rate=16000)])


def test_audio_that_is_not_wav_is_rejected():
    with pytest.raises(ValueError, match="WAV"):
        join_wav([make_wav(b"\x01\x00"), b"ID3\x04 not a wav file"])


def test_every_language_in_the_app_has_a_narration_voice():
    assert set(app_languages()) <= set(NARRATION_SPEAKERS)


@pytest.mark.parametrize("language, speaker", NARRATION_SPEAKERS.items())
def test_narration_voice_speaks_its_language(language, speaker):
    # Bulbul v4 Flash personas are named <voice>_<language>_<style>.
    assert speaker.split("_")[1] == language.split("-")[0]


def test_narration_voices_are_bulbul_v4_flash_speakers():
    sarvamai = pytest.importorskip("sarvamai")
    speaker_names = get_args(get_args(sarvamai.TextToSpeechSpeaker)[0])

    assert TTS_MODEL in get_args(get_args(sarvamai.TextToSpeechModel)[0])
    assert set(NARRATION_SPEAKERS.values()) <= set(speaker_names)


@pytest.fixture
def slide_audio():
    pytest.importorskip("pptx")
    import slide_audio

    return slide_audio


def narrated_slides(pptx: bytes):
    """(slide, narration shape) for each slide of a saved presentation that has one."""
    from pptx import Presentation

    return [
        (slide, shape)
        for slide in Presentation(io.BytesIO(pptx)).slides
        for shape in slide.shapes
        if shape.element.xpath("./p:nvPicPr/p:nvPr/a:audioFile")
    ]


def embedded_audio(slide, shape) -> bytes:
    """The audio a narration shape plays, checking it is linked the way PowerPoint links it."""
    nv_pr = shape.element.find("p:nvPicPr/p:nvPr", NAMESPACES)
    audio_rId = nv_pr.find("a:audioFile", NAMESPACES).get(f"{{{NAMESPACES['r']}}}link")
    media_rId = nv_pr.find("p:extLst/p:ext/p14:media", NAMESPACES).get(f"{{{NAMESPACES['r']}}}embed")
    audio, media = slide.part.rels[audio_rId], slide.part.rels[media_rId]

    assert (audio.reltype, media.reltype) == (AUDIO_RELATIONSHIP, MEDIA_RELATIONSHIP)
    assert audio.target_part is media.target_part
    assert audio.target_part.content_type == "audio/wav"
    assert str(audio.target_part.partname).endswith(".wav")

    click = shape.element.find("p:nvPicPr/p:cNvPr/a:hlinkClick", NAMESPACES)
    assert click.get("action") == "ppaction://media"
    played = slide.element.xpath("./p:timing//p:audio/p:cMediaNode/p:tgtEl/p:spTgt/@spid")
    assert played == [str(shape.shape_id)]
    return audio.target_part.blob


def test_audio_is_embedded_in_the_slide_the_way_powerpoint_stores_it(slide_audio):
    from pptx import Presentation

    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    clip = make_wav(b"\x01\x00" * 100)
    slide_audio.add_audio(slide, clip)
    saved = io.BytesIO()
    prs.save(saved)

    [(slide, shape)] = narrated_slides(saved.getvalue())
    assert shape.name == "Narration"
    assert embedded_audio(slide, shape) == clip
    assert 0 < shape.left and shape.left + shape.width <= prs.slide_width
    assert 0 < shape.top and shape.top + shape.height <= prs.slide_height
    with zipfile.ZipFile(saved) as package:
        assert '<Override PartName="/ppt/media/media1.wav" ContentType="audio/wav"/>' in (
            package.read("[Content_Types].xml").decode()
        )


def test_each_slide_plays_its_own_clip(slide_audio):
    from pptx import Presentation

    prs = Presentation()
    clips = [make_wav(b"\x01\x00"), make_wav(b"\x02\x00")]
    for clip in clips:
        slide_audio.add_audio(prs.slides.add_slide(prs.slide_layouts[1]), clip)
    saved = io.BytesIO()
    prs.save(saved)

    assert [embedded_audio(*narrated) for narrated in narrated_slides(saved.getvalue())] == clips


@pytest.fixture
def app_test(monkeypatch):
    """Runs the Streamlit app with the Sarvam API replaced by canned responses."""
    for module in ("pptx", "requests", "streamlit"):
        pytest.importorskip(module)
    import requests
    from streamlit.testing.v1 import AppTest

    calls = []
    tts = {"status": 200}
    slides = '[{"title": "Sun", "content": "- Hot\\n- Bright"}, {"title": "Moon", "content": "- Cold"}]'

    def post(url, headers=None, json=None, timeout=None):
        calls.append((url, headers, json))
        status = 200
        if url.endswith("/chat/completions"):
            body = {"choices": [{"message": {"content": slides}}]}
        elif url.endswith("/translate"):
            body = {"translated_text": json["input"].upper()}
        else:
            status = tts["status"]
            samples = bytes([len(calls) % 256, 0]) * 10
            body = {"audios": [base64.b64encode(make_wav(samples)).decode()]}
        return SimpleNamespace(status_code=status, json=lambda: body, raise_for_status=lambda: None)

    monkeypatch.setattr(requests, "post", post)
    monkeypatch.syspath_prepend(str(EXAMPLE_DIR))
    app = AppTest.from_file(str(EXAMPLE_DIR / "app.py"), default_timeout=30).run()
    app.calls, app.tts = calls, tts
    app.text_input[0].input("test-key")
    app.text_input[1].input("The sky")
    app.selectbox[0].select("hi-IN")
    app.slider[0].set_value(2)
    return app


def test_app_narrates_every_slide_in_the_presentation(app_test):
    app_test.button[0].click().run()

    assert not app_test.exception and not app_test.error
    tts_calls = [(headers, body) for url, headers, body in app_test.calls if url.endswith("/text-to-speech")]
    assert all(headers["api-subscription-key"] == "test-key" for headers, _ in tts_calls)
    assert [body for _, body in tts_calls] == [
        {"text": "SUN.\nHOT.\nBRIGHT.", "language_code": "hi-IN",
         "model": "bulbul:v4-flash", "speaker": "simran_hi_narration"},
        {"text": "MOON.\nCOLD.", "language_code": "hi-IN",
         "model": "bulbul:v4-flash", "speaker": "simran_hi_narration"},
    ]
    pptx = app_test.session_state.ppt_file.getvalue()
    narrations = [slide["narration"] for slide in app_test.session_state.slides]
    assert [embedded_audio(*narrated) for narrated in narrated_slides(pptx)] == narrations
    assert len(app_test.get("audio")) == 2


def test_app_leaves_out_narration_when_unticked(app_test):
    app_test.checkbox[0].uncheck()
    app_test.button[0].click().run()

    assert not app_test.exception and not app_test.error
    assert not any(url.endswith("/text-to-speech") for url, _, _ in app_test.calls)
    assert narrated_slides(app_test.session_state.ppt_file.getvalue()) == []
    assert not app_test.get("audio")


def test_app_stops_when_credits_run_out_during_narration(app_test):
    app_test.tts["status"] = 402
    app_test.button[0].click().run()

    assert not app_test.exception
    assert [error.value for error in app_test.error] == [
        "Your Sarvam API credits are exhausted. Add credits at https://indus.sarvam.ai and try again."
    ]
    assert app_test.session_state.stage == "enter_details"
