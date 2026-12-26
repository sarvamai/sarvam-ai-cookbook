"""Run split_audio_ffmpeg from the speech-to-text tutorial notebooks."""
import json
import shutil
import wave
from pathlib import Path

import pytest

GETTING_STARTED = Path(__file__).resolve().parents[1] / "getting-started"


def _write_silence(path, seconds):
    with wave.open(str(path), "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(8000)
        audio.writeframes(bytes(2 * 8000 * seconds))


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs FFmpeg")
@pytest.mark.parametrize(
    "notebook", ["stt/STT_API_Tutorial.ipynb", "stt-translate/STT_Translate_API_Tutorial.ipynb"]
)
def test_split_returns_only_chunks_of_the_given_file(notebook, tmp_path, monkeypatch):
    cells = json.loads((GETTING_STARTED / notebook).read_text(encoding="utf-8"))["cells"]
    source = next(
        code for code in ("".join(cell["source"]) for cell in cells) if "def split_audio_ffmpeg" in code
    )
    namespace = {}
    exec(source, namespace)
    split = namespace["split_audio_ffmpeg"]

    monkeypatch.chdir(tmp_path)
    _write_silence("meeting.wav", 5)
    _write_silence("song.wav", 1)
    Path("broken.wav").write_text("not audio")

    meeting = [str(Path("chunks", f"meeting_{i:03}.wav")) for i in range(3)]
    assert split("meeting.wav", chunk_duration=2) == meeting
    assert split("song.wav", chunk_duration=2) == [str(Path("chunks", "song_000.wav"))]
    assert split("broken.wav", chunk_duration=2) == []
