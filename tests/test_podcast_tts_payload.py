"""Source-level regression tests for the Sarvam podcast TTS request payload.

These tests do not call the API or require Node.js dependencies. They verify
that textToSpeech sends only the intended Bulbul TTS parameters.
"""

from pathlib import Path
import re
import unittest


SOURCE = (
    Path(__file__).resolve().parents[1]
    / "examples"
    / "sarvam-podcast-generator"
    / "inngest"
    / "podcast-generation.ts"
)


def _tts_request_body() -> str:
    source = SOURCE.read_text(encoding="utf-8")
    match = re.search(
        r"async function textToSpeech\(.*?body:\s*JSON\.stringify\(\s*(\{.*?\})\s*,?\s*\),",
        source,
        re.DOTALL,
    )
    if not match:
        raise AssertionError("Could not locate the textToSpeech JSON request body")
    return match.group(1)


class PodcastTtsPayloadTests(unittest.TestCase):
    def test_temperature_is_not_sent_to_tts_api(self) -> None:
        body = _tts_request_body()
        self.assertNotRegex(body, r"\btemperature\b")

    def test_required_bulbul_parameters_are_sent(self) -> None:
        body = _tts_request_body()
        for parameter in (
            "inputs",
            "target_language_code",
            "speaker",
            "pace",
            "speech_sample_rate",
            "model",
        ):
            with self.subTest(parameter=parameter):
                self.assertRegex(body, rf"\b{re.escape(parameter)}\b\s*:")

    def test_bulbul_v3_is_selected(self) -> None:
        body = _tts_request_body()
        self.assertRegex(body, r"model\s*:\s*['\"]bulbul:v3['\"]")


if __name__ == "__main__":
    unittest.main()
