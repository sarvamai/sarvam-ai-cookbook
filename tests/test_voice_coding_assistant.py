"""Tests for examples/voice_coding_assistant.

The route tests import the Flask app, so they need the example's requirements
(pip install -r examples/voice_coding_assistant/requirements.txt) and are skipped
otherwise, e.g. in CI, which installs only requirements-dev.txt.
"""
import importlib.util
import io
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

EXAMPLE_DIR = Path(__file__).resolve().parents[1] / "examples" / "voice_coding_assistant"
sys.path.insert(0, str(EXAMPLE_DIR))

from languages import DEFAULT_LANGUAGE, LANGUAGES, detect_language, file_name


@pytest.mark.parametrize(
    "prompt, language",
    [
        ("create linked list in java", "Java"),
        ("a Java 17 record for a user", "Java"),
        ("create a JavaScript debounce function", "JavaScript"),
        ("write a java script to validate a form", "JavaScript"),
        ("an express server in node.js", "JavaScript"),
        ("fizzbuzz in TypeScript", "TypeScript"),
        ("parse a json file in rust", "Rust"),
        ("python3 csv reader", "Python"),
        ("create fastapi crud application with postgres", "Python"),
        ("a stack in C++17", "C++"),
        ("a stack in C sharp", "C#"),
        ("sorting algorithm in PHP", "PHP"),
        ("a worker pool in golang", "Go"),
        ("go through a list and sum it in rust", "Rust"),
        # Saaras' codemix output, including a name with a Tamil suffix attached.
        ("मुझे Python में एक function चाहिए", "Python"),
        ("JavaScriptல் ஒரு function எழுது", "JavaScript"),
    ],
)
def test_detect_language(prompt, language):
    assert detect_language(prompt) == language


@pytest.mark.parametrize(
    "prompt", ["a good search algorithm", "parse a json file", "a trusted proxy"]
)
def test_detect_language_ignores_names_inside_other_words(prompt):
    assert detect_language(prompt) == DEFAULT_LANGUAGE


@pytest.mark.parametrize(
    "prompt, language",
    [
        # Saaras often writes framework names with a space, as they are spoken.
        ("Create a fast API CRUD application with POSTGRESQL", "Python"),
        ("a Django model for a blog", "Python"),
        ("a React component for a todo list", "JavaScript"),
        ("a node server with express", "JavaScript"),
        ("Write a Spring Boot REST API", "Java"),
        # A language the prompt names wins over a framework.
        ("a React component in TypeScript", "TypeScript"),
        ("a REST API like FastAPI but in Go", "Go"),
        ("Write a Go function that reverses a string", "Go"),
        ("a http server using go", "Go"),
    ],
)
def test_detect_language_from_frameworks_and_spoken_forms(prompt, language):
    assert detect_language(prompt) == language


@pytest.mark.parametrize(
    "prompt, language",
    [
        ("add a button to go back to the previous page", DEFAULT_LANGUAGE),
        ("a todo app with a go back button in React", "JavaScript"),
        ("let it go: a python script that plays a song", "Python"),
    ],
)
def test_detect_language_ignores_go_as_an_everyday_word(prompt, language):
    assert detect_language(prompt) == language


def test_detect_language_recognises_every_language_by_its_own_name():
    assert [detect_language(f"hello world in {name}") for name in LANGUAGES] == list(LANGUAGES)


@pytest.mark.parametrize(
    "language, code, expected",
    [
        ("Python", "print(1)", "main.py"),
        ("C#", "public class Todo {}", "Program.cs"),
        ("Java", "class Todo {}", "Main.java"),
        ("Java", "import java.util.*;\n\npublic class Todo {}", "Todo.java"),
        ("Java", "public final class Todo {}", "Todo.java"),
        ("Java", "public record Todo(int id) {}", "Todo.java"),
        ("Java", "class Todo {\n    public static class Item {}\n}", "Main.java"),
    ],
)
def test_file_name(language, code, expected):
    assert file_name(language, code) == expected


@pytest.fixture
def example(monkeypatch):
    """The example's app module, with its calls to the Sarvam API recorded."""
    for module in ("dotenv", "flask", "sarvamai"):
        pytest.importorskip(module)

    monkeypatch.setenv("SARVAM_API_KEY", "test-key")
    spec = importlib.util.spec_from_file_location("voice_coding_app", EXAMPLE_DIR / "app.py")
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, module)  # lets Flask find templates/
    spec.loader.exec_module(module)

    calls = {}

    def transcribe(**kwargs):
        calls["speech"] = kwargs
        return SimpleNamespace(transcript="मुझे Python में एक function चाहिए")

    def completions(**kwargs):
        calls["chat"] = kwargs
        message = SimpleNamespace(content=module.reply)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])

    module.reply = "print(1)"
    module.calls = calls
    module.client = SimpleNamespace(
        speech_to_text=SimpleNamespace(transcribe=transcribe),
        chat=SimpleNamespace(completions=completions),
    )
    return module


def _upload(example, **kwargs):
    audio = (io.BytesIO(b"recording"), "blob", "audio/webm;codecs=opus")
    return example.app.test_client().post("/speech-to-text", data={"audio": audio}, **kwargs)


def _generate(example, **body):
    return example.app.test_client().post("/generate-code", json=body)


def test_recording_is_sent_to_saaras_as_codemixed_speech(example):
    response = _upload(example)

    assert response.get_json() == {"text": "मुझे Python में एक function चाहिए"}
    call = example.calls["speech"]
    assert call["file"] == ("blob", b"recording", "audio/webm")
    assert (call["model"], call["mode"]) == ("saaras:v4", "codemix")
    assert call["language_code"] == "unknown"
    # Limits documented for keyterms: 50 terms of up to 64 characters.
    assert len(call["keyterms"]) <= 50
    assert all(len(term) <= 64 for term in call["keyterms"])


def test_speech_to_text_without_audio_is_a_bad_request(example):
    assert example.app.test_client().post("/speech-to-text").status_code == 400


def test_speech_to_text_returns_the_api_error_message(example):
    def fail(**kwargs):
        raise example.ApiError(status_code=403, body={"error": {"message": "Invalid API key"}})

    example.client.speech_to_text.transcribe = fail
    response = _upload(example)

    assert response.status_code == 500
    assert response.get_json() == {"error": "Invalid API key"}


def test_selected_language_overrides_the_prompt(example):
    example.reply = "fn main() {}"
    response = _generate(example, prompt="port this python script", language="Rust")

    assert response.get_json() == {
        "code": "fn main() {}",
        "language": "Rust",
        "file_name": "main.rs",
    }
    assert "Output ONLY Rust code" in example.calls["chat"]["messages"][0]["content"]


def test_language_is_detected_when_none_is_selected(example):
    response = _generate(example, prompt="a JavaScript debounce function", language="")

    assert response.get_json()["language"] == "JavaScript"


def test_unknown_language_is_a_bad_request(example):
    response = _generate(example, prompt="hello world", language="COBOL")

    assert response.status_code == 400
    assert "chat" not in example.calls


def test_empty_model_reply_is_a_clear_error(example):
    # The model can use its whole token budget on thinking and return no content.
    example.reply = None
    response = _generate(example, prompt="a CRUD app in python")

    assert response.status_code == 502
    assert "no code" in response.get_json()["error"]


@pytest.mark.parametrize("tag", ["", "python", "c++", "c#"])
def test_code_fence_is_removed_with_its_language_tag(example, tag):
    assert example.clean_code(f"```{tag}\nint x;\n```") == "int x;"


def test_page_offers_every_language(example):
    page = example.app.test_client().get("/").get_data(as_text=True)

    assert all(f"<option>{name}</option>" in page for name in LANGUAGES)
