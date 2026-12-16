import os

from dotenv import load_dotenv

SAMPLE_RATE = 16_000
DEFAULT_PAUSE_SECONDS = 1.5
DEFAULT_MAX_REFERENCE_SECONDS = 12.0
MAX_REFERENCE_SECONDS = 15.0
MIN_REFERENCE_SECONDS = 0.25
FINAL_TIMEOUT_SECONDS = 10.0

GEMMA_TIMEOUT_SECONDS = 20.0
GEMMA_MAX_ATTEMPTS = 3
GEMMA_BACKOFF_SECONDS = (1.0, 2.0)

CREDITS_EXHAUSTED = (
    "Your Sarvam API credits are exhausted. "
    "Add credits at https://indus.sarvam.ai and try again."
)


def is_out_of_credits(error) -> bool:
    """HTTP 402 means the account is out of credits; retrying won't help.

    Works for SDK errors (ApiError) and realtime `RealtimeError` messages,
    which both carry a `status_code`.
    """
    return getattr(error, "status_code", None) == 402

SOURCE_LANGUAGES: dict[str, str] = {
    "auto": "Auto detect",
    "as-IN": "Assamese",
    "bn-IN": "Bengali",
    "brx-IN": "Bodo",
    "doi-IN": "Dogri",
    "en-IN": "English",
    "gu-IN": "Gujarati",
    "hi-IN": "Hindi",
    "kn-IN": "Kannada",
    "kok-IN": "Konkani",
    "ks-IN": "Kashmiri",
    "mai-IN": "Maithili",
    "ml-IN": "Malayalam",
    "mni-IN": "Manipuri",
    "mr-IN": "Marathi",
    "ne-IN": "Nepali",
    "od-IN": "Odia",
    "pa-IN": "Punjabi",
    "sa-IN": "Sanskrit",
    "sat-IN": "Santali",
    "sd-IN": "Sindhi",
    "ta-IN": "Tamil",
    "te-IN": "Telugu",
    "ur-IN": "Urdu",
}

TARGET_LANGUAGES: dict[str, str] = {
    "as-IN": "Assamese",
    "bn-IN": "Bengali",
    "en-IN": "English",
    "gu-IN": "Gujarati",
    "hi-IN": "Hindi",
    "kn-IN": "Kannada",
    "ml-IN": "Malayalam",
    "mr-IN": "Marathi",
    "od-IN": "Odia",
    "pa-IN": "Punjabi",
    "ta-IN": "Tamil",
    "te-IN": "Telugu",
}


def to_saaras_language(code: str) -> str:
    return "or-IN" if code == "od-IN" else code


def get_api_key() -> str:
    load_dotenv()
    api_key = os.getenv("SARVAM_API_KEY")
    if not api_key:
        raise RuntimeError(
            "SARVAM_API_KEY is not set. Add it to your environment or a .env file."
        )
    return api_key
