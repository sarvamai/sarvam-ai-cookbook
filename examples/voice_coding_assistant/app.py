import os
import re
import tempfile
import json

from dotenv import load_dotenv
from flask import Flask, render_template, request, jsonify
from sarvamai import SarvamAI

load_dotenv()

app = Flask(__name__)

# =============================
# CONFIG
# =============================

SARVAM_API_KEY = os.getenv("SARVAM_API_KEY")

if not SARVAM_API_KEY:
    raise RuntimeError(
        "SARVAM_API_KEY is not set. Copy .env.example to .env and add your key."
    )

client = SarvamAI(
    api_subscription_key=SARVAM_API_KEY
)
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


# =============================
# UTIL: Detect language
# =============================

def detect_language(prompt: str) -> str:

    prompt = prompt.lower()

    if "java" in prompt:
        return "Java"
    elif "python" in prompt:
        return "Python"
    elif "c++" in prompt or "cpp" in prompt:
        return "C++"
    elif "c#" in prompt:
        return "C#"
    elif "javascript" in prompt or "js" in prompt:
        return "JavaScript"
    elif "typescript" in prompt:
        return "TypeScript"
    elif "go" in prompt:
        return "Go"
    elif "rust" in prompt:
        return "Rust"
    elif "php" in prompt:
        return "PHP"
    else:
        return "Java"   # default


# =============================
# UTIL: Clean markdown
# =============================

def clean_code(code: str) -> str:

    code = re.sub(r"```[a-zA-Z]*", "", code)
    code = code.replace("```", "")
    return code.strip()


# =============================
# ROUTES
# =============================

@app.route("/")
def home():
    return render_template("index.html")


# =============================
# SPEECH TO TEXT
# =============================

@app.route("/speech-to-text", methods=["POST"])
def speech_to_text():

    try:

        audio_file = request.files["audio"]

        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp.write(audio_file.read())
            tmp_path = tmp.name

        try:
            with open(tmp_path, "rb") as f:
                try:
                    response = client.speech_to_text.transcribe(
                        file=f,
                        model="saaras:v3",
                        mode="transcribe"
                    )
                except Exception as error:
                    if _is_insufficient_quota_response(error):
                        raise InsufficientCreditsError(INSUFFICIENT_CREDITS_MESSAGE) from None
                    raise
        finally:
            os.remove(tmp_path)

        return jsonify({
            "text": response.transcript
        })

    except InsufficientCreditsError as e:
        return jsonify({"error": str(e)}), 402
    except Exception as e:

        return jsonify({
            "error": str(e)
        }), 500


# =============================
# CODE GENERATION
# =============================

@app.route("/generate-code", methods=["POST"])
def generate_code():

    try:

        data = request.get_json()

        if not data or "prompt" not in data:
            return jsonify({"code": "Invalid request"}), 400

        prompt = data["prompt"]

        language = detect_language(prompt)

        system_prompt = f"""
You are a strict code generation engine.

Rules:
- Output ONLY {language} code
- No explanation
- No theory
- No markdown
- No extra text
- No headings
- Only pure executable {language} code

If user asks theory, convert to practical {language} code example.

Output code only.
"""

        try:
            response = client.chat.completions(
                model="sarvam-105b",
                messages=[
                    {
                        "role": "system",
                        "content": system_prompt
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=0.1,
                max_tokens=2000,
                top_p=0.9
            )
        except Exception as error:
            if _is_insufficient_quota_response(error):
                raise InsufficientCreditsError(INSUFFICIENT_CREDITS_MESSAGE) from None
            raise

        if not response.choices:
            return jsonify({
                "code": "Error generating code"
            }), 500

        code = response.choices[0].message.content

        code = clean_code(code)

        return jsonify({
            "code": code,
            "language": language
        })

    except InsufficientCreditsError as e:
        return jsonify({"error": str(e)}), 402
    except Exception as e:

        print("Error:", e)

        return jsonify({
            "code": f"Error: {str(e)}"
        }), 500


# =============================
# MAIN
# =============================

if __name__ == "__main__":
    app.run(debug=True)
