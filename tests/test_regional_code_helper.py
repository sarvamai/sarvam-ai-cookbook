"""Tests for examples/Regional_Code_Helper.

The app tests run the Streamlit script with Streamlit's AppTest, so they need the
example's requirements (pip install -r examples/Regional_Code_Helper/requirements.txt)
and are skipped otherwise, e.g. in CI, which installs only requirements-dev.txt.
The conversation tests always run.
"""
import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

EXAMPLE_DIR = Path(__file__).resolve().parents[1] / "examples" / "Regional_Code_Helper"

# Loaded under its own name so it can't clash with another example's module.
_spec = importlib.util.spec_from_file_location(
    "regional_code_helper_conversation", EXAMPLE_DIR / "conversation.py"
)
conversation = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(conversation)

FEATURES = conversation.FEATURES


def chunk(content=None, reasoning=None, finish_reason=None):
    """A streamed chat completion chunk, shaped like the sarvamai SDK's."""
    delta = SimpleNamespace(content=content, reasoning_content=reasoning)
    return SimpleNamespace(
        choices=[SimpleNamespace(delta=delta, finish_reason=finish_reason)]
    )


def answer_chunks(text, finish_reason="stop"):
    """The model reasons first, then streams the answer in two pieces."""
    middle = len(text) // 2
    return [
        chunk(reasoning="The student wants "),
        chunk(reasoning="a short answer."),
        chunk(content=text[:middle]),
        chunk(content=text[middle:]),
        chunk(finish_reason=finish_reason),
        SimpleNamespace(choices=[]),  # usage chunk
    ]


# -- conversation.py ---------------------------------------------------------


@pytest.mark.parametrize(
    "feature, text, content",
    [
        (
            "Explain a Concept",
            "  recursion  ",
            "Explain the concept of recursion in हिंदी. Also provide a simple code example.",
        ),
        (
            "Debug Code",
            "for i in range(3)\n    print(i)\n",
            "Debug this code and explain in हिंदी:\nfor i in range(3)\n    print(i)\n",
        ),
        (
            "Get Code Sample",
            "binary search",
            "Provide a code sample for binary search with explanations in हिंदी",
        ),
    ],
)
def test_first_question_keeps_the_prompt_for_each_feature(feature, text, content):
    question = conversation.first_question(FEATURES[feature], text, "हिंदी")

    assert question["role"] == "user"
    assert question["content"] == content


def test_first_question_is_shown_as_the_student_wrote_it():
    concept = conversation.first_question(FEATURES["Explain a Concept"], " __init__ ", "English")
    code = "    return x\n"
    debug = conversation.first_question(FEATURES["Debug Code"], code, "English")

    assert (concept["display"], concept["code"]) == ("__init__", False)
    # Code keeps its indentation.
    assert (debug["display"], debug["code"]) == (code, True)


def test_braces_in_the_students_text_are_kept():
    question = conversation.first_question(FEATURES["Debug Code"], "d = {x: 1}", "English")

    assert question["content"].endswith("d = {x: 1}")


def test_build_messages_sends_the_whole_conversation_after_the_rules():
    history = [
        {"role": "user", "content": "Explain recursion", "display": "recursion", "code": False},
        {"role": "assistant", "content": "A function that calls itself.", "cut_off": True},
        {"role": "user", "content": "Why does it need a base case?"},
    ]

    messages = conversation.build_messages("  You are a tutor.\n  ", "தமிழ்", history)

    assert messages[0] == {
        "role": "system",
        "content": "You are a tutor.\n\n"
        + conversation.FOLLOW_UP_RULE.format(language="தமிழ்"),
    }
    assert "Answer them in தமிழ்." in messages[0]["content"]
    # Only role and content are sent, in order.
    assert messages[1:] == [
        {"role": "user", "content": "Explain recursion"},
        {"role": "assistant", "content": "A function that calls itself."},
        {"role": "user", "content": "Why does it need a base case?"},
    ]
    assert history[0]["display"] == "recursion"


def test_reply_yields_only_the_answer():
    chunks = [
        chunk(reasoning="The student wants a short answer."),
        chunk(content="Recursion is "),
        chunk(content="a function calling itself."),
        chunk(finish_reason="stop"),
        SimpleNamespace(choices=[]),  # usage chunk
    ]
    reply = conversation.Reply(iter(chunks))

    assert list(reply) == ["Recursion is ", "a function calling itself."]
    assert reply.text == "Recursion is a function calling itself."
    assert reply.finish_reason == "stop"
    assert not reply.cut_off


def test_reply_cut_off_at_the_length_limit():
    reply = conversation.Reply(iter(answer_chunks("Step 1", finish_reason="length")))
    list(reply)

    assert reply.text == "Step 1"
    assert reply.cut_off


def test_reply_with_only_reasoning_has_no_text():
    reply = conversation.Reply(
        iter([chunk(reasoning="Thinking..."), chunk(finish_reason="length")])
    )

    assert list(reply) == []
    assert reply.text == ""
    assert reply.cut_off


# -- coding_assistant.py, run with Streamlit's AppTest -----------------------


class FakeSarvam:
    """Stands in for sarvamai.SarvamAI and records each chat request."""

    def __init__(self, replies, requests, **kwargs):
        self.kwargs = kwargs
        self._replies = replies
        self._requests = requests
        self.chat = SimpleNamespace(completions=self.completions)

    def completions(self, **kwargs):
        self._requests.append(kwargs)
        reply = self._replies.pop(0)

        # Like the SDK, nothing is sent until the stream is read.
        def stream():
            for item in reply:
                if isinstance(item, BaseException):
                    raise item
                yield item

        return stream()


@pytest.fixture
def app(monkeypatch):
    """The example's Streamlit app, with its requests to Sarvam recorded."""
    for module in ("dotenv", "sarvamai", "streamlit"):
        pytest.importorskip(module)
    import dotenv
    import sarvamai
    from streamlit.testing.v1 import AppTest

    monkeypatch.setenv("SARVAM_API_KEY", "test-key")
    # Don't let a developer's own .env change the key under test.
    monkeypatch.setattr(dotenv, "load_dotenv", lambda *args, **kwargs: False)
    monkeypatch.syspath_prepend(str(EXAMPLE_DIR))

    replies, requests, clients = [], [], []

    def make_client(**kwargs):
        client = FakeSarvam(replies, requests, **kwargs)
        clients.append(client)
        return client

    monkeypatch.setattr(sarvamai, "SarvamAI", make_client)

    # Other examples also have a config.py; import this example's own.
    own_modules = ("config", "conversation")
    saved = {name: sys.modules.pop(name) for name in own_modules if name in sys.modules}
    test = AppTest.from_file(str(EXAMPLE_DIR / "coding_assistant.py"), default_timeout=30)
    test.replies = replies
    test.requests = requests
    test.clients = clients
    yield test
    for name in own_modules:
        sys.modules.pop(name, None)
    sys.modules.update(saved)


def messages_shown(test):
    """(role, text) for each chat message on the page."""
    shown = []
    for message in test.chat_message:
        values = [getattr(element, "value", None) for element in message.children.values()]
        shown.append((message.name, "".join(v for v in values if isinstance(v, str))))
    return shown


def ask(test, text, *answers, feature="Explain a Concept"):
    test.replies.extend(answers)
    test.radio[0].set_value(feature).run()
    if FEATURES[feature].takes_code:
        test.text_area[0].set_value(text)
    else:
        test.text_input[0].set_value(text)
    test.button[0].click().run()
    assert not test.exception


def follow_up(test, text, *answers):
    test.replies.extend(answers)
    test.chat_input[0].set_value(text).run()
    assert not test.exception


def test_answer_is_streamed_and_stays_on_the_page(app):
    app.run()
    ask(app, "recursion", answer_chunks("Recursion is a function calling itself."))

    request = app.requests[0]
    assert request["stream"] is True
    assert request["model"] == "sarvam-105b"
    assert [m["role"] for m in request["messages"]] == ["system", "user"]
    assert request["messages"][1]["content"] == (
        "Explain the concept of recursion in English. Also provide a simple code example."
    )
    assert app.clients[0].kwargs == {"api_subscription_key": "test-key", "timeout": 120}
    expected = [
        ("user", "recursion"),
        ("assistant", "Recursion is a function calling itself."),
    ]
    assert messages_shown(app) == expected

    # Before, the answer disappeared as soon as anything else on the page changed.
    app.selectbox[0].set_value("hi-IN").run()
    assert messages_shown(app) == expected
    assert len(app.requests) == 1


def test_follow_up_is_sent_with_the_conversation(app):
    app.run()
    ask(app, "recursion", answer_chunks("A function that calls itself."))
    assert len(app.chat_input) == 1

    app.selectbox[0].set_value("ta-IN").run()
    follow_up(app, "Why does it need a base case?", answer_chunks("Otherwise it never stops."))

    messages = app.requests[1]["messages"]
    assert [m["role"] for m in messages] == ["system", "user", "assistant", "user"]
    assert messages[2]["content"] == "A function that calls itself."
    assert messages[3]["content"] == "Why does it need a base case?"
    # The follow-up is answered in the language selected now.
    assert "Answer them in தமிழ்." in messages[0]["content"]
    assert messages_shown(app)[2:] == [
        ("user", "Why does it need a base case?"),
        ("assistant", "Otherwise it never stops."),
    ]


def test_students_text_is_not_rendered_as_markdown(app):
    app.run()
    ask(app, "__init__ and *args", answer_chunks("`__init__` sets up a new object."))
    follow_up(app, "what about **kwargs?", answer_chunks("They collect keyword arguments."))

    for index, text in [(0, "__init__ and *args"), (2, "what about **kwargs?")]:
        user_message = app.chat_message[index]
        assert [element.value for element in user_message.text] == [text]
        assert len(user_message.markdown) == 0
    # Answers are Markdown.
    assert app.chat_message[1].markdown[0].value == "`__init__` sets up a new object."


def test_code_to_debug_is_shown_as_code(app):
    code = "def total(items):\n    return sum(items) / len(items)"
    app.run()
    ask(app, code, answer_chunks("An empty list divides by zero."), feature="Debug Code")

    assert app.requests[0]["messages"][1]["content"] == (
        f"Debug this code and explain in English:\n{code}"
    )
    user_message = app.chat_message[0]
    assert [element.value for element in user_message.code] == [code]


def test_each_feature_keeps_its_own_conversation(app):
    app.run()
    ask(app, "recursion", answer_chunks("A function that calls itself."))

    app.radio[0].set_value("Get Code Sample").run()
    assert messages_shown(app) == []
    assert len(app.chat_input) == 0

    app.radio[0].set_value("Explain a Concept").run()
    assert messages_shown(app)[1] == ("assistant", "A function that calls itself.")


def test_new_question_starts_a_new_conversation(app):
    app.run()
    ask(app, "recursion", answer_chunks("A function that calls itself."))
    follow_up(app, "Show an example", answer_chunks("def f(n): ..."))
    ask(app, "closures", answer_chunks("A function that remembers its scope."))

    assert [m["role"] for m in app.requests[2]["messages"]] == ["system", "user"]
    assert messages_shown(app) == [
        ("user", "closures"),
        ("assistant", "A function that remembers its scope."),
    ]


def test_failed_follow_up_is_not_added_to_the_conversation(app):
    from sarvamai.core.api_error import ApiError

    app.run()
    ask(app, "recursion", answer_chunks("A function that calls itself."))
    error = ApiError(status_code=403, body={"error": {"message": "Invalid API key"}})
    follow_up(app, "Why?", [error])

    assert [e.value for e in app.error] == ["Error calling Sarvam API: Invalid API key"]

    # A dropped connection partway through the answer is handled the same way.
    follow_up(app, "And then?", [chunk(content="Partly "), ConnectionError("reset")])
    assert [e.value for e in app.error] == ["Error calling Sarvam API: reset"]

    follow_up(app, "Show an example", answer_chunks("def f(n): ..."))
    messages = app.requests[3]["messages"]
    assert [m["content"] for m in messages[1:]] == [
        "Explain the concept of recursion in English. Also provide a simple code example.",
        "A function that calls itself.",
        "Show an example",
    ]


def test_out_of_credits_shows_the_credits_message(app):
    from sarvamai.core.api_error import ApiError

    app.run()
    error = ApiError(status_code=402, body={"error": {"message": "Payment required"}})
    ask(app, "recursion", [error])

    assert [e.value for e in app.error] == [
        "Your Sarvam API credits are exhausted. "
        "Add credits at https://indus.sarvam.ai and try again."
    ]
    assert app.session_state["conversations"]["Explain a Concept"] == []
    assert len(app.chat_input) == 0


def test_answer_cut_off_at_the_length_limit_is_kept_with_a_note(app):
    app.run()
    ask(app, "sorting", answer_chunks("Step 1: compare", finish_reason="length"))

    assert "may be cut off" in app.caption[0].value
    app.selectbox[0].set_value("hi-IN").run()
    assert "may be cut off" in app.caption[0].value
    assert app.session_state["conversations"]["Explain a Concept"][1]["cut_off"] is True


def test_reply_with_no_answer_is_an_error(app):
    app.run()
    ask(app, "sorting", [chunk(reasoning="Let me think..."), chunk(finish_reason="length")])

    assert "reached the length limit before it could answer" in app.error[0].value
    assert app.session_state["conversations"]["Explain a Concept"] == []


def test_empty_question_is_not_sent(app):
    app.run()
    ask(app, "   ")

    assert app.warning[0].value == FEATURES["Explain a Concept"].missing_input
    assert app.requests == []


def test_missing_api_key_is_explained(app, monkeypatch):
    monkeypatch.delenv("SARVAM_API_KEY")
    app.run()

    assert "SARVAM_API_KEY is not set" in app.error[0].value
    assert app.clients == []
