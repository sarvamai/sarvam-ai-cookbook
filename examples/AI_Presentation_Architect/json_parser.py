import json


def _is_slide_list(value) -> bool:
    """The app expects a non-empty JSON array of slide objects."""
    return (
        isinstance(value, list)
        and len(value) > 0
        and all(isinstance(item, dict) for item in value)
    )


def parse_json_response(response_text: str) -> list:
    """Extract the list of slides from an AI response.

    The model may wrap the JSON in Markdown code fences (```json or ```JSON)
    or add text before or after it, e.g. "Here is your presentation: ...".
    We try every "[" in the text and return the first one that parses as a
    list of objects, so brackets in the surrounding text (like "[5 slides]")
    are skipped.
    """
    response_text = (response_text or "").strip()

    if not response_text:
        raise ValueError("The model returned an empty response.")

    decoder = json.JSONDecoder()
    start = response_text.find("[")

    while start != -1:
        try:
            result, _ = decoder.raw_decode(response_text, start)
        except json.JSONDecodeError:
            result = None

        if _is_slide_list(result):
            return result

        start = response_text.find("[", start + 1)

    raise ValueError("No valid JSON found in the model response.")
