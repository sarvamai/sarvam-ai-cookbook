# Import necessary libraries
import argparse  # This is for parsing command-line arguments (like your API key).
import json
import requests  # This is for making HTTP requests to the Sarvam AI API.


INSUFFICIENT_CREDITS_MESSAGE = "Sarvam API credits exhausted. Your Sarvam AI account does not have sufficient API credits to complete this request. Please check your account balance and add credits through the Sarvam AI Dashboard."


class InsufficientCreditsError(Exception):
    pass


def _is_insufficient_quota_response(response):
    response_object = getattr(response, "response", response)
    if getattr(response, "status_code", None) == 402 or getattr(response_object, "status_code", None) == 402:
        return True
    try:
        payload = response_object if isinstance(response_object, dict) else response_object.json()
    except (AttributeError, ValueError):
        payload = getattr(response, "body", getattr(response_object, "body", None))
        if isinstance(payload, (str, bytes, bytearray)):
            try:
                payload = json.loads(payload)
            except (TypeError, ValueError):
                return False
    if not isinstance(payload, dict):
        return False
    error = payload.get("error")
    codes = [payload.get("code"), payload.get("error_code")]
    codes.extend((getattr(response, "code", None), getattr(response, "type", None), getattr(response, "error_code", None)))
    if isinstance(error, dict):
        codes.extend((error.get("code"), error.get("type")))
    return "insufficient_quota_error" in codes


# This function sends the full conversation to the Sarvam AI API and gets a response.
def get_chat_response(api_key, messages):
    """
    Get a response from the Sarvam AI Chat Completions API.

    `messages` is the full conversation history so the bot remembers context.
    """
    # These are the headers for the API request, including your API key for authorization.
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    # This is the data payload for the API request.
    data = {
        "model": "sarvam-105b",  # Specifies the model to use.
        "max_tokens": 2000,  # reasoning model needs a token budget or content is empty
        "messages": messages,  # The full conversation history.
        "temperature": 0.7,  # Controls the creativity of the response.
    }
    # This sends the request to the Sarvam AI API.
    response = requests.post(
        "https://api.sarvam.ai/v1/chat/completions", headers=headers, json=data
    )
    if _is_insufficient_quota_response(response):
        raise InsufficientCreditsError(INSUFFICIENT_CREDITS_MESSAGE)
    response.raise_for_status()  # This will raise an error if the request fails.
    # This extracts the bot's message from the JSON response.
    return response.json()["choices"][0]["message"]["content"]


# This is the main function that runs when you execute the script.
def main():
    # This sets up the command-line argument parser to accept your API key.
    parser = argparse.ArgumentParser(description="Basic Sarvam AI Chatbot")
    parser.add_argument("--api-key", required=True, help="Your Sarvam AI API key.")
    args = parser.parse_args()

    # The conversation history. The system message guides the bot's behavior and
    # is kept at the top so context is preserved across turns.
    messages = [
        {"role": "system", "content": "You are a helpful assistant."},
    ]

    print("Chatbot initialized. Type your question (or 'exit'/'quit' to stop).")

    # Keep chatting until the user decides to quit.
    while True:
        try:
            user_input = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break

        if not user_input:
            continue
        if user_input.lower() in ("exit", "quit"):
            print("Goodbye!")
            break

        # Add the user's message to the conversation.
        messages.append({"role": "user", "content": user_input})

        try:
            # Get the bot's response using the full conversation history.
            bot_response = get_chat_response(args.api_key, messages)
            print(f"Bot: {bot_response}")
            # Remember the bot's reply so it has context for the next turn.
            messages.append({"role": "assistant", "content": bot_response})
        except InsufficientCreditsError as e:
            print(str(e))
            messages.pop()
        except requests.exceptions.RequestException as e:
            print(f"An error occurred: {e}")
            # Drop the failed user turn so history stays consistent.
            messages.pop()


# This ensures that the main() function is called when the script is run directly.
if __name__ == "__main__":
    main()
