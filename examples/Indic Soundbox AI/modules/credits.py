"""Shared handling for an exhausted Sarvam account (HTTP 402)."""

CREDITS_EXHAUSTED = (
    "Your Sarvam API credits are exhausted. "
    "Add credits at https://indus.sarvam.ai and try again."
)


class InsufficientCreditsError(Exception):
    """The Sarvam account has no credits left (HTTP 402). Retrying won't help."""


def raise_if_out_of_credits(response):
    if response.status_code == 402:
        raise InsufficientCreditsError(CREDITS_EXHAUSTED)
