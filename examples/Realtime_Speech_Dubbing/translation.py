import asyncio
import json
from collections.abc import Awaitable, Callable
from typing import Any

import httpx

from config import (
    GEMMA_BACKOFF_SECONDS,
    GEMMA_MAX_ATTEMPTS,
    GEMMA_TIMEOUT_SECONDS,
    SOURCE_LANGUAGES,
    TARGET_LANGUAGES,
)

RETRYABLE_STATUS_CODES = {408, 429, 500, 502, 503, 504}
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
SYSTEM_PROMPT = (
    "You are an expert simultaneous interpreter for live stage speech. "
    "Translate for natural, fluent, contextually accurate delivery in the target "
    "language's native script. Prefer idiomatic, contextually appropriate phrasing "
    "over literal word-for-word translation while preserving meaning, intent, tone, "
    "register, names, numbers, and domain terminology. Use the supplied preceding "
    "source/translation pairs to maintain consistency in terminology, pronouns, and "
    "style. Do not add explanations, commentary, or content not present in the source. "
    "Do not repeat or duplicate abbreviations in parentheses after their translated "
    "forms, such as 'টিটিএস (TTS)'. Write all numbers as words in the target "
    "language, not digits. Write abbreviations without internal periods, such as "
    "'এআই' rather than 'এ.আই.'."
)


class TranslationError(Exception):
    pass


class GemmaTranslator:
    def __init__(
        self,
        client: Any,
        timeout_seconds: float = GEMMA_TIMEOUT_SECONDS,
        max_attempts: int = GEMMA_MAX_ATTEMPTS,
        backoff_seconds: tuple[float, ...] = GEMMA_BACKOFF_SECONDS,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ):
        self.client = client
        self.timeout_seconds = timeout_seconds
        self.max_attempts = max_attempts
        self.backoff_seconds = backoff_seconds
        self.sleep = sleep

    async def translate(
        self,
        text: str,
        source_language: str | None,
        target_language: str,
        context: list[tuple[str, str]] | None = None,
    ) -> str:
        source_key = source_language or "auto"
        source_name = SOURCE_LANGUAGES.get(source_key, source_key)
        target_name = TARGET_LANGUAGES.get(target_language, target_language)

        def translation_prompt(source_text):
            return (
                f"Translate the following text from {source_name} to {target_name}. "
                "Return only the translation in the target language's native script. "
                "Preserve meaning, names, and numbers. "
                "Do not add explanations or added commentary.\n\n"
                f"Text:\n{source_text}"
            )

        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        for prior_source, prior_translation in (context or [])[-3:]:
            messages.append(
                {"role": "user", "content": translation_prompt(prior_source)}
            )
            messages.append({"role": "assistant", "content": prior_translation})
        messages.append({"role": "user", "content": translation_prompt(text)})
        last_error = None

        for attempt in range(self.max_attempts):
            try:
                response = await asyncio.wait_for(
                    self.client.chat.completions_v2(
                        messages=messages,
                        model="gemma4",
                        stream=False,
                    ),
                    timeout=self.timeout_seconds,
                )
                try:
                    content = response.choices[0].message.content
                except (AttributeError, IndexError, TypeError) as error:
                    raise TranslationError("Gemma returned a malformed response.") from error
                if not isinstance(content, str) or not content.strip():
                    raise TranslationError("Gemma returned blank translation content.")
                return content.strip()
            except InsufficientCreditsError:
                raise
            except TranslationError:
                raise
            except Exception as error:
                if _is_insufficient_quota_response(error):
                    raise InsufficientCreditsError(INSUFFICIENT_CREDITS_MESSAGE) from None
                status_code = getattr(error, "status_code", None)
                retryable = isinstance(
                    error, (asyncio.TimeoutError, httpx.TransportError)
                ) or status_code in RETRYABLE_STATUS_CODES
                if not retryable:
                    if status_code is None:
                        raise TranslationError(
                            "Gemma translation failed with a non-retryable error."
                        ) from error
                    raise TranslationError(
                        f"Gemma translation failed with HTTP {status_code}."
                    ) from error
                last_error = error
                if attempt == self.max_attempts - 1:
                    break
                await self.sleep(self.backoff_seconds[attempt])

        raise TranslationError(
            f"Gemma translation failed after {self.max_attempts} attempts."
        ) from last_error
