"""Reply language and conversation history for the soundbox agent.

This module has no third-party imports, so its rules can be tested on their own.
"""

# The languages Bulbul can speak, with the script each one is written in. The
# agent replies in the language the merchant spoke, so the reply is always text
# that Bulbul can read aloud.
REPLY_LANGUAGES = {
    "en-IN": ("English", "Latin"),
    "hi-IN": ("Hindi", "Devanagari"),
    "bn-IN": ("Bengali", "Bengali"),
    "gu-IN": ("Gujarati", "Gujarati"),
    "kn-IN": ("Kannada", "Kannada"),
    "ml-IN": ("Malayalam", "Malayalam"),
    "mr-IN": ("Marathi", "Devanagari"),
    "od-IN": ("Odia", "Odia"),
    "pa-IN": ("Punjabi", "Gurmukhi"),
    "ta-IN": ("Tamil", "Tamil"),
    "te-IN": ("Telugu", "Telugu"),
}
DEFAULT_REPLY_LANGUAGE = "hi-IN"

# Other codes for languages Bulbul speaks: language identification can return
# en-US for English, and some Sarvam APIs write Odia as or-IN.
LANGUAGE_ALIASES = {"en-US": "en-IN", "or-IN": "od-IN"}

# How many earlier turns (a question and its answer) go back to the model with
# each new question.
MAX_HISTORY_TURNS = 5


def reply_language(language_code):
    """Return the language to reply in for a detected language code.

    A missing code, or a language Bulbul can't speak such as Urdu, falls back
    to Hindi.
    """
    if not isinstance(language_code, str):
        return DEFAULT_REPLY_LANGUAGE
    code = LANGUAGE_ALIASES.get(language_code, language_code)
    return code if code in REPLY_LANGUAGES else DEFAULT_REPLY_LANGUAGE


def reply_language_instruction(language_code):
    """The part of the system prompt that sets the reply language.

    The rest of the prompt and its examples are in Hindi, so this says plainly
    that they only show what to say, not which language to say it in.
    """
    name, script = REPLY_LANGUAGES[language_code]
    return (
        f"उत्तर की भाषा: {name} ({language_code})\n"
        f"Write your whole reply in {name}, in {script} script, including the "
        f"WhatsApp/Facebook and loan offers and any numbers. The instructions "
        f"and examples above are in Hindi only to show what to say and how to "
        f"say it."
    )


def clean_history(history):
    """Check the earlier turns sent by the page and keep the most recent ones.

    `history` is a list of messages, each a merchant question (role "user")
    followed by the agent's answer (role "assistant"). Returns at most
    MAX_HISTORY_TURNS turns, or raises ValueError if `history` isn't valid.
    """
    if history is None:
        return []
    if not isinstance(history, list) or len(history) % 2:
        raise ValueError("history must be a list of questions, each followed by its answer")

    cleaned = []
    for index, message in enumerate(history):
        role = "user" if index % 2 == 0 else "assistant"
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str) or not content.strip() or message.get("role") != role:
            raise ValueError(f"history[{index}] must be a {role} message with text")
        cleaned.append({"role": role, "content": content})
    return cleaned[-2 * MAX_HISTORY_TURNS:]
