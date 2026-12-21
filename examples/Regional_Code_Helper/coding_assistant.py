import itertools

import streamlit as st
from sarvamai import SarvamAI
from sarvamai.core.api_error import ApiError

from config import (
    SARVAM_API_KEY,
    SUPPORTED_LANGUAGES,
    SYSTEM_PROMPTS
)
from conversation import FEATURES, Reply, build_messages, first_question

CREDITS_EXHAUSTED = (
    "Your Sarvam API credits are exhausted. "
    "Add credits at https://indus.sarvam.ai and try again."
)
CUT_OFF = (
    "This answer reached the length limit and may be cut off. "
    "Ask for the rest as a follow-up question."
)

# sarvam-105b thinks before it answers, and the thinking counts toward
# max_tokens, so a small budget leaves little or nothing for the answer.
MAX_TOKENS = 8000


def error_message(error):
    """Use the API's own message, not the SDK's dump of headers, status and body."""
    try:
        return error.body["error"]["message"]
    except (AttributeError, KeyError, TypeError):
        return str(error)


class CodingAssistant:
    def __init__(self):
        # Answers are streamed, so this is the longest wait for the next piece.
        self.client = SarvamAI(api_subscription_key=SARVAM_API_KEY, timeout=120)

    def reply(self, messages):
        """Ask sarvam-105b for the next answer, streamed as it is written."""
        return Reply(
            self.client.chat.completions(
                model="sarvam-105b",
                messages=messages,
                max_tokens=MAX_TOKENS,
                temperature=0.7,
                stream=True,
            )
        )


def show_message(message):
    with st.chat_message(message["role"]):
        if message["role"] == "assistant":
            st.markdown(message["content"])
            if message.get("cut_off"):
                st.caption(CUT_OFF)
        elif message.get("code"):
            st.code(message["display"], language=None)
        else:
            # The student's own words, shown as typed rather than as Markdown,
            # so names like __init__ and *args are not turned into formatting.
            st.text(message.get("display", message["content"]))


def answer(assistant, conversation, question, system_prompt, language):
    """Show the question, stream the answer, then add both to the conversation.

    Nothing is added if the request fails, so a question is never sent again
    without its answer.
    """
    show_message(question)
    messages = build_messages(system_prompt, language, conversation + [question])

    with st.chat_message("assistant"):
        try:
            reply = assistant.reply(messages)
            pieces = iter(reply)
            with st.spinner("Thinking..."):
                first = next(pieces, "")
            st.write_stream(itertools.chain([first], pieces))
        except ApiError as error:
            # HTTP 402 means the account is out of credits; retrying won't help.
            # st.stop() ends this run and is not caught by `except Exception`.
            if error.status_code == 402:
                st.error(CREDITS_EXHAUSTED)
                st.stop()
            st.error(f"Error calling Sarvam API: {error_message(error)}")
            return
        except Exception as error:
            st.error(f"Error calling Sarvam API: {error}")
            return

        if not reply.text.strip():
            if reply.cut_off:
                st.error(
                    "The model reached the length limit before it could answer. "
                    "Try a shorter or more specific question."
                )
            else:
                st.error("The model returned an empty answer. Please try again.")
            return
        if reply.cut_off:
            st.caption(CUT_OFF)

    conversation.extend([
        question,
        {"role": "assistant", "content": reply.text, "cut_off": reply.cut_off},
    ])


def main():
    st.title("AI Coding Assistant for Indian Students")

    if not SARVAM_API_KEY:
        st.error(
            "SARVAM_API_KEY is not set. Add it to a .env file next to "
            "coding_assistant.py, as described in the README."
        )
        st.stop()

    # Initialize the assistant
    assistant = CodingAssistant()

    # Language selection
    language = st.selectbox(
        "Select your preferred language",
        options=list(SUPPORTED_LANGUAGES.keys()),
        format_func=lambda x: SUPPORTED_LANGUAGES[x]
    )
    language_name = SUPPORTED_LANGUAGES[language]

    # Feature selection
    feature_name = st.radio("What would you like to do?", list(FEATURES))
    feature = FEATURES[feature_name]
    system_prompt = SYSTEM_PROMPTS[feature.prompt]

    if feature.takes_code:
        text = st.text_area(feature.input_label)
    else:
        text = st.text_input(feature.input_label)
    asked = st.button(feature.button)
    if asked and not text.strip():
        st.warning(feature.missing_input)
        asked = False

    # Each feature keeps its own conversation while the page is open.
    conversations = st.session_state.setdefault("conversations", {})
    conversation = conversations.setdefault(feature_name, [])

    if asked:
        # A new question starts a new conversation.
        conversation.clear()
    for message in conversation:
        show_message(message)
    if asked:
        question = first_question(feature, text, language_name)
        answer(assistant, conversation, question, system_prompt, language_name)

    # Follow-up questions are sent with the conversation so far.
    if conversation:
        follow_up = st.chat_input("Ask a follow-up question")
        if follow_up and follow_up.strip():
            question = {"role": "user", "content": follow_up.strip()}
            answer(assistant, conversation, question, system_prompt, language_name)


if __name__ == "__main__":
    main()
