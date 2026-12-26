"""Behaviour test for examples/Multilingual_Chatbot.

It imports the example itself, so it needs its requirements
(pip install -r examples/Multilingual_Chatbot/requirements.txt) and is skipped
otherwise, e.g. in CI, which installs only requirements-dev.txt.
"""
import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest

requests = pytest.importorskip("requests")

CHATBOT = Path(__file__).resolve().parents[1] / "examples" / "Multilingual_Chatbot" / "chatbot.py"


def test_failed_request_is_not_kept_in_history(monkeypatch):
    # Loaded by path because QuickStart_Chatbot has a chatbot.py too.
    module_spec = importlib.util.spec_from_file_location("multilingual_chatbot", CHATBOT)
    module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)

    reply = SimpleNamespace(
        status_code=200,
        raise_for_status=lambda: None,
        json=lambda: {"choices": [{"message": {"content": "reply"}}]},
    )
    outcomes = iter([reply, requests.exceptions.ReadTimeout(), requests.exceptions.ReadTimeout(), reply])
    sent = []

    def post(url, json, **kwargs):
        sent.append([message["content"] for message in json["messages"][1:]])
        outcome = next(outcomes)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(module.requests, "post", post)
    bot = module.MultilingualChatbot("test-key")
    for text in ("My name is Asha", "What is 2+2?", "What is 2+2?", "What is my name?"):
        bot.get_chat_response(text)

    assert sent[-1] == ["My name is Asha", "reply", "What is my name?"]
