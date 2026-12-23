import os
import re

from dotenv import load_dotenv
from flask import Flask, render_template, request, jsonify
from sarvamai import SarvamAI
from sarvamai.core.api_error import ApiError

from languages import LANGUAGES, detect_language, file_name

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

# Saaras listens for these names, which are easy to mishear in a spoken request.
SPEECH_KEYTERMS = [
    *LANGUAGES, "Spring Boot", "FastAPI", "Django", "Flask", "Node.js", "React",
    "REST API", "PostgreSQL", "MongoDB", "JSON", "SQL"
]

CREDITS_EXHAUSTED = (
    "Your Sarvam API credits are exhausted. "
    "Add credits at https://indus.sarvam.ai and try again."
)


def is_out_of_credits(error: Exception) -> bool:
    """HTTP 402 means the account is out of credits; retrying won't help."""
    return isinstance(error, ApiError) and error.status_code == 402


def error_message(error: Exception) -> str:
    """Use the API's own message, not the SDK's dump of headers, status and body."""
    try:
        return error.body["error"]["message"]
    except (AttributeError, KeyError, TypeError):
        return str(error)


# =============================
# UTIL: Clean markdown
# =============================

def clean_code(code: str) -> str:

    code = re.sub(r"```[\w+#]*", "", code)
    code = code.replace("```", "")
    return code.strip()


# =============================
# ROUTES
# =============================

@app.route("/")
def home():
    return render_template("index.html", languages=LANGUAGES)


# =============================
# SPEECH TO TEXT
# =============================

@app.route("/speech-to-text", methods=["POST"])
def speech_to_text():

    try:

        audio_file = request.files.get("audio")

        if audio_file is None:
            return jsonify({"error": "No audio was uploaded"}), 400

        response = client.speech_to_text.transcribe(
            # Browsers record WebM, MP4 or Ogg, so pass on the type they report.
            file=(audio_file.filename, audio_file.read(), audio_file.mimetype),
            model="saaras:v4",
            # Keeps English words in Latin script inside an Indic sentence:
            # "मुझे Python में एक function चाहिए".
            mode="codemix",
            language_code="unknown",
            keyterms=SPEECH_KEYTERMS
        )

        return jsonify({
            "text": response.transcript
        })

    except Exception as e:

        if is_out_of_credits(e):
            return jsonify({"error": CREDITS_EXHAUSTED}), 402

        return jsonify({
            "error": error_message(e)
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

        language = data.get("language") or detect_language(prompt)

        if language not in LANGUAGES:
            return jsonify({"error": f"Unsupported language: {language}"}), 400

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
            # sarvam-105b thinks before it answers, and the thinking counts toward
            # max_tokens. At 2000 a CRUD app used the whole budget on thinking.
            max_tokens=8000,
            top_p=0.9
        )

        if not response.choices:
            return jsonify({
                "code": "Error generating code"
            }), 500

        code = response.choices[0].message.content

        if not code:
            return jsonify({
                "error": "The model returned no code. Try again with a smaller request."
            }), 502

        code = clean_code(code)

        return jsonify({
            "code": code,
            "language": language,
            "file_name": file_name(language, code)
        })

    except Exception as e:

        if is_out_of_credits(e):
            return jsonify({"error": CREDITS_EXHAUSTED}), 402

        print("Error:", e)

        return jsonify({
            "code": f"Error: {str(e)}"
        }), 500


# =============================
# MAIN
# =============================

if __name__ == "__main__":
    app.run(debug=os.getenv('FLASK_DEBUG', 'False').lower() == 'true')
