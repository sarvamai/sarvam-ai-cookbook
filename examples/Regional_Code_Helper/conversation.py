"""Conversation state for the coding assistant.

Kept free of Streamlit and the Sarvam SDK so it can be tested on its own.
A conversation is a list of messages, each a dict with a "role" and the
"content" sent to the model. The first question also carries "display", the
student's own text, shown in place of the prompt built from it, and "code",
set when that text is code. An answer carries "cut_off", set when it reached
the token limit.
"""
from dataclasses import dataclass

FOLLOW_UP_RULE = (
    "The student can ask follow-up questions about your earlier answers. "
    "Answer them in {language}. Keep code, keywords and error messages as they are."
)


@dataclass(frozen=True)
class Feature:
    """One of the things the assistant can do, and how its first question is asked."""

    prompt: str  # key in config.SYSTEM_PROMPTS
    input_label: str
    button: str
    missing_input: str
    question: str  # filled in with the student's {text} and the {language} name
    takes_code: bool = False


FEATURES = {
    "Explain a Concept": Feature(
        prompt="concept_explanation",
        input_label="Enter the programming concept you want to learn about",
        button="Explain",
        missing_input="Enter a programming concept first.",
        question="Explain the concept of {text} in {language}. Also provide a simple code example.",
    ),
    "Debug Code": Feature(
        prompt="code_debugging",
        input_label="Paste your code here",
        button="Debug",
        missing_input="Paste the code you want to debug first.",
        question="Debug this code and explain in {language}:\n{text}",
        takes_code=True,
    ),
    "Get Code Sample": Feature(
        prompt="code_sample",
        input_label="Enter the topic or problem you want a code sample for",
        button="Get Sample",
        missing_input="Enter a topic or problem first.",
        question="Provide a code sample for {text} with explanations in {language}",
    ),
}


def first_question(feature, text, language):
    """The message that starts a conversation, shown as the student wrote it."""
    if not feature.takes_code:
        text = text.strip()
    return {
        "role": "user",
        "content": feature.question.format(text=text, language=language),
        "display": text,
        "code": feature.takes_code,
    }


def build_messages(system_prompt, language, conversation):
    """The messages for the next request: instructions, then the conversation so far.

    The language is read on every request, so changing it applies to the next answer.
    """
    rules = f"{system_prompt.strip()}\n\n{FOLLOW_UP_RULE.format(language=language)}"
    return [{"role": "system", "content": rules}] + [
        {"role": message["role"], "content": message["content"]} for message in conversation
    ]


class Reply:
    """The answer in a streamed chat completion.

    Iterating yields the answer as it arrives. sarvam-105b reasons before it
    answers and streams that as reasoning_content, which is not part of the
    answer, so nothing is yielded until the answer starts.
    """

    def __init__(self, chunks):
        self._chunks = chunks
        self._pieces = []
        self.finish_reason = None

    def __iter__(self):
        for chunk in self._chunks:
            # A final usage chunk can arrive with no choices.
            for choice in chunk.choices:
                if choice.finish_reason:
                    self.finish_reason = choice.finish_reason
                if choice.delta.content:
                    self._pieces.append(choice.delta.content)
                    yield choice.delta.content

    @property
    def text(self):
        return "".join(self._pieces)

    @property
    def cut_off(self):
        return self.finish_reason == "length"
