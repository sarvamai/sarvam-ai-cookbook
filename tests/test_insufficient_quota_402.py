import asyncio
from contextlib import nullcontext
import importlib.util
import os
import sys
import types
from pathlib import Path

import pytest
import requests


ROOT = Path(__file__).resolve().parents[1]
MESSAGE = (
    "Sarvam API credits exhausted. Your Sarvam AI account does not have sufficient "
    "API credits to complete this request. Please check your account balance and "
    "add credits through the Sarvam AI Dashboard."
)


class FakeResponse:
    def __init__(self, status_code=200, payload=None, json_error=None, text=""):
        self.status_code = status_code
        self.payload = payload
        self.json_error = json_error
        self.text = text
        self.ok = status_code < 400

    def json(self):
        if self.json_error:
            raise self.json_error
        return self.payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}", response=self)


class State(dict):
    def __getattr__(self, key):
        try:
            return self[key]
        except KeyError as error:
            raise AttributeError(key) from error

    def __setattr__(self, key, value):
        self[key] = value


def _streamlit_stub():
    module = types.ModuleType("streamlit")
    module.session_state = State()
    module.set_page_config = lambda *args, **kwargs: None
    module.title = lambda *args, **kwargs: None
    module.header = lambda *args, **kwargs: None
    module.text_input = lambda *args, **kwargs: ""
    module.selectbox = lambda label, options, **kwargs: options[0]
    module.slider = lambda *args, **kwargs: kwargs.get("value", 5)
    module.button = lambda *args, **kwargs: False
    module.radio = lambda label, options, **kwargs: options[0]
    module.spinner = lambda *args, **kwargs: nullcontext()
    module.warning = lambda *args, **kwargs: None
    module.info = lambda *args, **kwargs: None
    module.error = lambda *args, **kwargs: None
    module.markdown = lambda *args, **kwargs: None
    return module


def _fastapi_stub():
    module = types.ModuleType("fastapi")

    class HTTPException(Exception):
        def __init__(self, status_code, detail):
            self.status_code = status_code
            self.detail = detail
            super().__init__(detail)

    class FastAPI:
        def get(self, *args, **kwargs):
            return lambda function: function

        def post(self, *args, **kwargs):
            return lambda function: function

        def add_middleware(self, *args, **kwargs):
            return None

    module.HTTPException = HTTPException
    module.FastAPI = FastAPI
    module.Request = type("Request", (), {})
    responses = types.ModuleType("fastapi.responses")
    responses.HTMLResponse = type("HTMLResponse", (), {})
    templating = types.ModuleType("fastapi.templating")
    templating.Jinja2Templates = lambda **kwargs: object()
    middleware = types.ModuleType("fastapi.middleware")
    cors = types.ModuleType("fastapi.middleware.cors")
    cors.CORSMiddleware = type("CORSMiddleware", (), {})
    module.responses = responses
    module.templating = templating
    module.middleware = middleware
    sys.modules["fastapi.responses"] = responses
    sys.modules["fastapi.templating"] = templating
    sys.modules["fastapi.middleware"] = middleware
    sys.modules["fastapi.middleware.cors"] = cors
    return module


def _pptx_stub():
    module = types.ModuleType("pptx")
    module.Presentation = lambda: None
    util = types.ModuleType("pptx.util")
    util.Inches = lambda value: value
    module.util = util
    sys.modules["pptx.util"] = util
    return module


def _load_module(name, relative_path, extra_paths=(), streamlit_stub=False):
    inserted_paths = [str(ROOT / path) for path in reversed(extra_paths)]
    for path in inserted_paths:
        sys.path.insert(0, path)
    old_streamlit = sys.modules.get("streamlit")
    if streamlit_stub:
        sys.modules["streamlit"] = _streamlit_stub()
    path = ROOT / relative_path
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    finally:
        for path in inserted_paths:
            if path in sys.path:
                sys.path.remove(path)
        if streamlit_stub:
            if old_streamlit is None:
                sys.modules.pop("streamlit", None)
            else:
                sys.modules["streamlit"] = old_streamlit
    return module


@pytest.fixture(scope="module")
def modules():
    old_stdin, old_stdout = sys.stdin, sys.stdout
    original_key = os.environ.get("SARVAM_API_KEY")
    original_fastapi = sys.modules.get("fastapi")
    original_pptx = sys.modules.get("pptx")
    original_pptx_util = sys.modules.get("pptx.util")
    fastapi_missing = True
    pptx_missing = importlib.util.find_spec("pptx") is None
    if fastapi_missing:
        sys.modules["fastapi"] = _fastapi_stub()
    if pptx_missing:
        sys.modules["pptx"] = _pptx_stub()
    os.environ["SARVAM_API_KEY"] = "private-api-key"
    try:
        original_config = sys.modules.get("config")
        regional_code = _load_module("quota_regional_code", "examples/Regional_Code_Helper/coding_assistant.py", extra_paths=("examples/Regional_Code_Helper",), streamlit_stub=True)
        if original_config is None:
            sys.modules.pop("config", None)
        else:
            sys.modules["config"] = original_config
        loaded = {
            "birthday": _load_module("quota_birthday", "examples/Birthday_Song_Generator/backend/main.py"),
            "chatbot": _load_module("quota_chatbot", "examples/Multilingual_Chatbot/chatbot.py"),
            "travel": _load_module("quota_travel", "examples/Travel_Planner/sarvam_utils.py"),
            "asr": _load_module("quota_asr", "examples/Indic Soundbox AI/modules/asr.py"),
            "lid": _load_module("quota_lid", "examples/Indic Soundbox AI/modules/lid.py"),
            "llm": _load_module("quota_llm", "examples/Indic Soundbox AI/modules/llm.py"),
            "tts": _load_module("quota_tts", "examples/Indic Soundbox AI/modules/tts.py"),
            "feedback": _load_module("quota_feedback", "examples/Multilingual_Customer_Feedback_Analyzer/feedback_analyzer.py"),
            "presentation": _load_module("quota_presentation", "examples/AI_Presentation_Architect/app.py", streamlit_stub=True),
            "regional_code": regional_code,
            "regional_doubt": _load_module("quota_regional_doubt", "examples/Regional_Doubt_Solver/homework_helper.py"),
            "quickstart": _load_module("quota_quickstart", "examples/QuickStart_Chatbot/chatbot.py"),
        }
    finally:
        sys.stdin, sys.stdout = old_stdin, old_stdout
        if original_key is None:
            os.environ.pop("SARVAM_API_KEY", None)
        else:
            os.environ["SARVAM_API_KEY"] = original_key
        if fastapi_missing:
            sys.modules.pop("fastapi.responses", None)
            sys.modules.pop("fastapi.templating", None)
            sys.modules.pop("fastapi.middleware", None)
            sys.modules.pop("fastapi.middleware.cors", None)
            if original_fastapi is None:
                sys.modules.pop("fastapi", None)
            else:
                sys.modules["fastapi"] = original_fastapi
        if pptx_missing:
            if original_pptx is None:
                sys.modules.pop("pptx", None)
            else:
                sys.modules["pptx"] = original_pptx
            if original_pptx_util is None:
                sys.modules.pop("pptx.util", None)
            else:
                sys.modules["pptx.util"] = original_pptx_util
    return loaded


def _bind_post(monkeypatch, module, responses):
    pending = iter(responses)
    count = {"value": 0}

    def post(*args, **kwargs):
        count["value"] += 1
        return next(pending)

    monkeypatch.setattr(module.requests, "post", post)
    return count


@pytest.fixture
def dubbing_modules():
    package_directory = ROOT / "examples" / "Realtime_Speech_Dubbing"
    old_modules = {name: sys.modules.get(name) for name in ("config", "audio", "sarvamai", "httpx")}
    sys.path.insert(0, str(package_directory))

    config_spec = importlib.util.spec_from_file_location("config", package_directory / "config.py")
    config_module = importlib.util.module_from_spec(config_spec)
    sys.modules["config"] = config_module
    config_spec.loader.exec_module(config_module)

    audio_module = types.ModuleType("audio")
    audio_module.validate_reference_pcm = lambda pcm: 1.0
    sys.modules["audio"] = audio_module

    sarvam_module = types.ModuleType("sarvamai")
    for symbol in ("AsyncSarvamAI", "RealtimeAudioInput", "RealtimeEnd", "RealtimePing"):
        setattr(sarvam_module, symbol, type(symbol, (), {}))
    sys.modules["sarvamai"] = sarvam_module

    httpx_module = types.ModuleType("httpx")
    httpx_module.TransportError = type("TransportError", (Exception,), {})
    sys.modules["httpx"] = httpx_module

    try:
        streams = _load_module(
            "quota_dubbing_streams",
            "examples/Realtime_Speech_Dubbing/sarvam_streams.py",
            extra_paths=("examples/Realtime_Speech_Dubbing",),
        )
        translation = _load_module(
            "quota_dubbing_translation",
            "examples/Realtime_Speech_Dubbing/translation.py",
            extra_paths=("examples/Realtime_Speech_Dubbing",),
        )
        yield streams, translation
    finally:
        while str(package_directory) in sys.path:
            sys.path.remove(str(package_directory))
        for name, old_module in old_modules.items():
            if old_module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = old_module


@pytest.mark.parametrize("body_error", [ValueError("bad json"), ValueError("empty body")])
def test_quota_helpers_detect_empty_or_malformed_402(modules, body_error):
    response = FakeResponse(402, json_error=body_error, text="raw secret response")
    for module in modules.values():
        if hasattr(module, "_is_insufficient_quota_response"):
            assert module._is_insufficient_quota_response(response)


@pytest.mark.parametrize(
    "payload",
    [
        {"error": {"code": "insufficient_quota_error"}},
        {"error": {"type": "insufficient_quota_error"}},
        {"code": "insufficient_quota_error"},
        {"error_code": "insufficient_quota_error"},
    ],
)
def test_quota_helpers_detect_supported_json_code_fields(modules, payload):
    response = FakeResponse(200, payload=payload)
    for module in modules.values():
        if hasattr(module, "_is_insufficient_quota_response"):
            assert module._is_insufficient_quota_response(response)


@pytest.mark.parametrize("status_code", [400, 403, 429, 500])
def test_quota_helpers_preserve_nonquota_http_statuses(modules, status_code):
    response = FakeResponse(
        status_code,
        payload={"error": {"code": "invalid_api_key"}},
    )
    for module in modules.values():
        if hasattr(module, "_is_insufficient_quota_response"):
            assert not module._is_insufficient_quota_response(response)


def test_quota_helpers_ignore_malformed_non_402_json(modules):
    response = FakeResponse(500, json_error=ValueError("malformed"), text="private body")
    for module in modules.values():
        if hasattr(module, "_is_insufficient_quota_response"):
            assert not module._is_insufficient_quota_response(response)


def _quota_endpoint_cases(modules):
    return [
        ("chatbot", modules["chatbot"].MultilingualChatbot("private-api-key").translate_text, ("hello", "english")),
        ("chatbot", modules["chatbot"].MultilingualChatbot("private-api-key").get_chat_response, ("hello",)),
        ("travel", modules["travel"].detect_language, ("hello",)),
        ("travel", modules["travel"].translate_text, ("hello", "hi")),
        ("travel", modules["travel"].transliterate_text, ("नमस्ते", "hi-IN", "ta-IN")),
        ("travel", modules["travel"].generate_itinerary, ("Pune", 2, ["food"], "low")),
        ("asr", modules["asr"].speech_to_text, (b"audio",)),
        ("lid", modules["lid"].identify_language, ("hello",)),
        ("llm", modules["llm"].get_chat_completion, ("hello",)),
        ("tts", modules["tts"]._call_sarvam_tts, ("hello", "en-IN")),
        ("feedback", modules["feedback"].FeedbackAnalyzer("private-api-key").detect_language, ("hello",)),
        ("feedback", modules["feedback"].FeedbackAnalyzer("private-api-key").translate_text, ("hello", "hi-IN")),
        ("feedback", modules["feedback"].FeedbackAnalyzer("private-api-key").analyze_text, ("hello",)),
        ("presentation", modules["presentation"].generate_english_presentation, ("topic", "private-api-key", 2)),
        ("presentation", modules["presentation"].translate_content, ("hello", "hi-IN", "private-api-key")),
        ("regional_code", modules["regional_code"].CodingAssistant().call_sarvam_api, ([{"role": "user", "content": "hello"}],)),
        ("regional_doubt", modules["regional_doubt"].identify_language, ("hello", "private-api-key")),
        ("regional_doubt", modules["regional_doubt"].get_explanation, ("hello", "en-IN", 5, "private-api-key")),
        ("quickstart", modules["quickstart"].get_chat_response, ("private-api-key", [{"role": "user", "content": "hello"}])),
    ]


@pytest.mark.parametrize(
    "response",
    [
        FakeResponse(402, json_error=ValueError("not json"), text="authorization=secret raw error"),
        FakeResponse(403, payload={"error": {"code": "insufficient_quota_error", "message": "secret raw body"}}),
    ],
)
def test_quota_responses_raise_safe_errors_without_leaking(modules, monkeypatch, response):
    for module_name, function, args in _quota_endpoint_cases(modules):
        module = modules[module_name]
        monkeypatch.setattr(module, "SARVAM_API_KEY", "private-api-key", raising=False)
        _bind_post(monkeypatch, module, [response])
        with pytest.raises(Exception) as caught:
            function(*args)
        assert str(caught.value) == MESSAGE
        assert "private-api-key" not in str(caught.value)
        assert "secret raw" not in str(caught.value)
        assert "authorization" not in str(caught.value).lower()


def test_birthday_generator_returns_http_402_with_safe_detail(modules, monkeypatch):
    module = modules["birthday"]
    response = FakeResponse(402, json_error=ValueError("empty"), text="private body")
    _bind_post(monkeypatch, module, [response])
    answers = module.UserAnswers(answers=["a"] * 10)

    with pytest.raises(module.HTTPException) as caught:
        asyncio.run(module.generate_song(answers))

    assert caught.value.status_code == 402
    assert caught.value.detail == MESSAGE


def test_travel_translation_stops_on_quota_chunk(modules, monkeypatch):
    module = modules["travel"]
    responses = [
        FakeResponse(200, payload={"translated_text": "first"}),
        FakeResponse(402, json_error=ValueError("no body"), text="private"),
    ]
    count = _bind_post(monkeypatch, module, responses)

    with pytest.raises(module.InsufficientCreditsError) as caught:
        module.translate_text("x" * 1800, "hi")

    assert str(caught.value) == MESSAGE
    assert count["value"] == 2


def test_tts_reraises_quota_without_requesting_more_chunks(modules, monkeypatch):
    module = modules["tts"]
    monkeypatch.setattr(module, "SARVAM_API_KEY", "private-api-key")
    monkeypatch.setattr(module, "TTS_CHARACTER_LIMIT", 10)
    response = FakeResponse(402, payload={"error": {"type": "insufficient_quota_error"}})
    count = _bind_post(monkeypatch, module, [response])

    with pytest.raises(module.InsufficientCreditsError) as caught:
        module.text_to_speech("This is longer than ten characters.", "en-IN")

    assert str(caught.value) == MESSAGE
    assert count["value"] == 1


def _success_endpoint_cases(modules):
    assistant = modules["chatbot"].MultilingualChatbot("private-api-key")
    feedback = modules["feedback"].FeedbackAnalyzer("private-api-key")
    return [
        ("chatbot", assistant.translate_text, ("hello", "english"), {"translated_text": "hola"}, "hola"),
        ("chatbot", assistant.get_chat_response, ("hello",), {"choices": [{"message": {"content": "answer"}}]}, {"response": "answer", "language": "english"}),
        ("travel", modules["travel"].detect_language, ("hello",), {"language_code": "en-IN"}, {"language_code": "en-IN"}),
        ("travel", modules["travel"].translate_text, ("hello", "hi"), {"translated_text": "नमस्ते"}, {"translated_text": "नमस्ते"}),
        ("travel", modules["travel"].transliterate_text, ("नमस्ते", "hi-IN", "ta-IN"), {"transliterated_text": "வணக்கம்"}, {"transliterated_text": "வணக்கம்"}),
        ("travel", modules["travel"].generate_itinerary, ("Pune", 2, ["food"], "low"), {"choices": []}, {"choices": []}),
        ("asr", modules["asr"].speech_to_text, (b"audio",), {"transcript": "hello"}, "hello"),
        ("lid", modules["lid"].identify_language, ("hello",), {"language_code": "en-IN"}, {"language_code": "en-IN"}),
        ("llm", modules["llm"].get_chat_completion, ("hello",), {"choices": [{"message": {"content": "नमस्ते"}}]}, "नमस्ते"),
        ("tts", modules["tts"]._call_sarvam_tts, ("hello", "en-IN"), {"audios": ["a" * 100]}, "a" * 100),
        ("feedback", feedback.detect_language, ("hello",), {"language_code": "en-IN"}, {"language_code": "en-IN"}),
        ("feedback", feedback.translate_text, ("नमस्ते", "hi-IN"), {"translated_text": "hello"}, "hello"),
        ("feedback", feedback.analyze_text, ("hello",), {"choices": [{"message": {"content": '{"sentiment":"positive"}'}}]}, {"sentiment": "positive"}),
        ("presentation", modules["presentation"].generate_english_presentation, ("topic", "private-api-key", 2), {"choices": [{"message": {"content": "[]"}}]}, []),
        ("presentation", modules["presentation"].translate_content, ("hello", "hi-IN", "private-api-key"), {"translated_text": "नमस्ते"}, "नमस्ते"),
        ("regional_code", modules["regional_code"].CodingAssistant().call_sarvam_api, ([{"role": "user", "content": "hello"}],), {"choices": [{"message": {"content": "answer"}}]}, "answer"),
        ("regional_doubt", modules["regional_doubt"].identify_language, ("hello", "private-api-key"), {"language_code": "en-IN"}, {"language_code": "en-IN"}),
        ("regional_doubt", modules["regional_doubt"].get_explanation, ("hello", "en-IN", 5, "private-api-key"), {"choices": []}, {"choices": []}),
        ("quickstart", modules["quickstart"].get_chat_response, ("private-api-key", [{"role": "user", "content": "hello"}]), {"choices": [{"message": {"content": "answer"}}]}, "answer"),
    ]


@pytest.mark.parametrize("case_index", range(19))
def test_normal_200_responses_preserve_success_returns(modules, monkeypatch, case_index):
    module_name, function, args, payload, expected = _success_endpoint_cases(modules)[case_index]
    module = modules[module_name]
    monkeypatch.setattr(module, "SARVAM_API_KEY", "private-api-key", raising=False)
    _bind_post(monkeypatch, module, [FakeResponse(200, payload=payload)])

    assert function(*args) == expected


def test_birthday_normal_200_response_preserves_song_result(modules, monkeypatch):
    module = modules["birthday"]
    response = FakeResponse(200, payload={"choices": [{"message": {"content": "Happy birthday"}}]})
    _bind_post(monkeypatch, module, [response])

    result = asyncio.run(module.generate_song(module.UserAnswers(answers=["a"] * 10)))

    assert result == {"quotes": "Happy birthday"}


def test_chatbot_keeps_429_as_rate_limit_fallback(modules, monkeypatch):
    module = modules["chatbot"]
    chatbot = module.MultilingualChatbot("private-api-key")
    _bind_post(monkeypatch, module, [FakeResponse(429, payload={"error": {"code": "rate_limit_error"}})])

    result = chatbot.get_chat_response("hello")

    assert result["response"] == chatbot.error_messages["english"]
    assert "credits exhausted" not in result["response"]


def test_feedback_quota_does_not_print_raw_body(modules, monkeypatch, capsys):
    analyzer = modules["feedback"].FeedbackAnalyzer("private-api-key")
    _bind_post(
        monkeypatch,
        modules["feedback"],
        [FakeResponse(402, json_error=ValueError("invalid"), text="api-subscription-key: private")],
    )

    with pytest.raises(modules["feedback"].InsufficientCreditsError):
        analyzer.translate_text("hello", "hi-IN")

    assert capsys.readouterr().out == ""


def test_birthday_nonquota_http_error_remains_502(modules, monkeypatch):
    module = modules["birthday"]
    _bind_post(monkeypatch, module, [FakeResponse(500, payload={"error": "server error"})])

    with pytest.raises(module.HTTPException) as caught:
        asyncio.run(module.generate_song(module.UserAnswers(answers=["a"] * 10)))

    assert caught.value.status_code == 502


def test_timeout_behavior_is_not_classified_as_quota(modules, monkeypatch):
    module = modules["chatbot"]
    chatbot = module.MultilingualChatbot("private-api-key")
    monkeypatch.setattr(
        module.requests,
        "post",
        lambda *args, **kwargs: (_ for _ in ()).throw(requests.exceptions.Timeout("timed out")),
    )

    result = chatbot.get_chat_response("hello")

    assert result["response"] == chatbot.error_messages["english"]
    assert "credits exhausted" not in result["response"]


@pytest.mark.parametrize("status_code", [400, 403, 500])
def test_feedback_http_errors_keep_existing_request_exception(modules, monkeypatch, status_code):
    module = modules["feedback"]
    analyzer = module.FeedbackAnalyzer("private-api-key")
    _bind_post(
        monkeypatch,
        module,
        [FakeResponse(status_code, payload={"error": {"code": "invalid_api_key"}})],
    )

    with pytest.raises(requests.HTTPError) as caught:
        analyzer.detect_language("hello")

    assert f"HTTP {status_code}" in str(caught.value)
    assert not isinstance(caught.value, module.InsufficientCreditsError)


def test_sdk_style_exception_body_is_parsed_without_json_method(modules):
    class SDKResponse:
        status_code = 429
        body = b'{"error":{"code":"insufficient_quota_error"}}'

    class SDKError(Exception):
        status_code = 429
        response = SDKResponse()

    for module in modules.values():
        if hasattr(module, "_is_insufficient_quota_response"):
            assert module._is_insufficient_quota_response(SDKError("private raw response"))


def test_multilingual_chatbot_main_prints_credit_error(modules, monkeypatch, capsys):
    module = modules["chatbot"]

    class FailingChatbot:
        def __init__(self, api_key):
            pass

        def get_chat_response(self, user_input):
            raise module.InsufficientCreditsError(MESSAGE)

    monkeypatch.setattr(module, "MultilingualChatbot", FailingChatbot)
    monkeypatch.setattr(sys, "argv", ["chatbot", "--api-key", "private-api-key"])
    answers = iter(["hello", "quit"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(answers))

    module.main()

    output = capsys.readouterr().out
    assert MESSAGE in output
    assert "private-api-key" not in output


def test_regional_doubt_main_prints_credit_error(modules, monkeypatch, capsys):
    module = modules["regional_doubt"]
    monkeypatch.setattr(module, "identify_language", lambda *args: (_ for _ in ()).throw(module.InsufficientCreditsError(MESSAGE)))
    monkeypatch.setattr(sys, "argv", ["homework_helper", "question", "--api-key", "private-api-key"])

    module.main()

    output = capsys.readouterr().out
    assert output.strip() == MESSAGE
    assert "private-api-key" not in output


def test_regional_code_ui_displays_credit_message(modules, monkeypatch):
    module = modules["regional_code"]
    messages = []

    class FailingAssistant:
        def explain_concept(self, concept, language):
            raise module.InsufficientCreditsError(MESSAGE)

    monkeypatch.setattr(module, "CodingAssistant", FailingAssistant)
    monkeypatch.setattr(module.st, "selectbox", lambda label, options, **kwargs: options[0])
    monkeypatch.setattr(module.st, "radio", lambda label, options, **kwargs: options[0])
    monkeypatch.setattr(module.st, "text_input", lambda *args, **kwargs: "loops")
    monkeypatch.setattr(module.st, "button", lambda label, **kwargs: label == "Explain")
    monkeypatch.setattr(module.st, "spinner", lambda *args, **kwargs: nullcontext())
    monkeypatch.setattr(module.st, "error", messages.append)

    module.main()

    assert messages == [MESSAGE]


def test_dubbing_voice_clone_sdk_raises_safe_quota_error(dubbing_modules):
    streams, _ = dubbing_modules

    class SDKResponse:
        status_code = 402
        body = b"private authorization response"

    class SDKError(Exception):
        status_code = 402
        response = SDKResponse()

    class VoiceCloning:
        async def convert(self, **kwargs):
            raise SDKError("raw secret body")

    fake_client = types.SimpleNamespace(voice_cloning=VoiceCloning())
    wrapper = streams.VoiceCloningClient(fake_client, "en-IN", voice_id="voice-id")

    with pytest.raises(streams.InsufficientCreditsError) as caught:
        asyncio.run(wrapper.synthesize("hello"))

    assert str(caught.value) == MESSAGE
    assert "private" not in str(caught.value)


def test_dubbing_translation_does_not_retry_quota(dubbing_modules):
    _, translation_module = dubbing_modules
    calls = {"count": 0}
    waits = []

    class SDKError(Exception):
        status_code = 402
        body = b'{"error":{"code":"insufficient_quota_error"}}'

    class Chat:
        async def completions_v2(self, **kwargs):
            calls["count"] += 1
            raise SDKError("private raw response")

    async def sleep(delay):
        waits.append(delay)

    translator = translation_module.GemmaTranslator(
        types.SimpleNamespace(chat=Chat()),
        max_attempts=3,
        sleep=sleep,
    )

    with pytest.raises(translation_module.InsufficientCreditsError) as caught:
        asyncio.run(translator.translate("hello", "en-IN", "hi-IN"))

    assert str(caught.value) == MESSAGE
    assert calls["count"] == 1
    assert waits == []