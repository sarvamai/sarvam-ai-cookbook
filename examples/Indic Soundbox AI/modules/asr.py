import requests
import os
import json
from dotenv import load_dotenv

load_dotenv()

SARVAM_API_KEY = os.getenv("SARVAM_API_KEY")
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

def speech_to_text(audio_blob):
    """
    Sends audio data to Sarvam ASR API and returns the transcript.
    """
    if not SARVAM_API_KEY:
        raise ValueError("SARVAM_API_KEY not found in environment variables.")

    files = {'file': ('input.wav', audio_blob, 'audio/wav')}
    data = {
        'model': 'saaras:v3',
        'language_code': 'unknown'
    }
    headers = {'api-subscription-key': SARVAM_API_KEY}

    response = requests.post('https://api.sarvam.ai/speech-to-text', files=files, data=data, headers=headers)

    if _is_insufficient_quota_response(response):
        raise InsufficientCreditsError(INSUFFICIENT_CREDITS_MESSAGE)
    if not response.ok:
        raise Exception(f"ASR API request failed with status {response.status_code}: {response.text}")

    return response.json().get("transcript") 