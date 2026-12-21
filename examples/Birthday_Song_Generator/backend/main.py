from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import HTMLResponse, Response
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from pydantic import AfterValidator, BaseModel, Field
from typing import Annotated
import base64
import requests
from dotenv import load_dotenv
import os
from pathlib import Path
from song_narration import (
    DEFAULT_LANGUAGE,
    NARRATION_SPEAKERS,
    SONG_LANGUAGES,
    TTS_MODEL,
    join_wav,
    narration_text,
    split_for_tts,
)

# Load .env file
load_dotenv()
SARVAM_API_KEY = os.getenv("SARVAM_API_KEY")

CHAT_API_URL = "https://api.sarvam.ai/v1/chat/completions"
TTS_API_URL = "https://api.sarvam.ai/text-to-speech"

# A 12-line song is far shorter. This stops one request from spending many
# text-to-speech calls.
MAX_SONG_CHARACTERS = 5000

app = FastAPI()

BASE_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

# Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    return templates.TemplateResponse(request, "index.html", {"languages": SONG_LANGUAGES})


def supported_language(code: str) -> str:
    if code not in SONG_LANGUAGES:
        raise ValueError(f"Unsupported language. Choose one of: {', '.join(SONG_LANGUAGES)}")
    return code


SongLanguage = Annotated[str, AfterValidator(supported_language)]

# Input models
class UserAnswers(BaseModel):
    answers: list[str] = Field(..., min_length=10, max_length=10)
    language: SongLanguage = DEFAULT_LANGUAGE

class Song(BaseModel):
    song: str = Field(..., min_length=1, max_length=MAX_SONG_CHARACTERS)
    language: SongLanguage


def require_api_key():
    if not SARVAM_API_KEY:
        raise HTTPException(
            status_code=500,
            detail="SARVAM_API_KEY is not configured. Set it in your environment or .env file."
        )


def post_to_sarvam(url: str, payload: dict, timeout) -> dict:
    """Send `payload` to a Sarvam API and return the JSON reply.

    Raises HTTPException with 402 when the account is out of credits, and with
    502 when the request fails for any other reason.
    """
    try:
        response = requests.post(
            url,
            headers={
                "api-subscription-key": SARVAM_API_KEY
            },
            json=payload,
            timeout=timeout,
        )
        # HTTP 402 means the account is out of credits; retrying won't help.
        if response.status_code == 402:
            raise HTTPException(
                status_code=402,
                detail="Your Sarvam API credits are exhausted. "
                "Add credits at https://indus.sarvam.ai and try again.",
            )
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Sarvam API request failed: {exc}"
        ) from exc


@app.post("/generate-song")
async def generate_song(data: UserAnswers):
    require_api_key()

    name = data.answers[0]
    color = data.answers[1]
    hobby = data.answers[2]
    friend = data.answers[3]
    food = data.answers[4]
    place = data.answers[5]
    memory = data.answers[6]
    habit = data.answers[7]
    nickname = data.answers[8]
    wish = data.answers[9]

    language = SONG_LANGUAGES[data.language]
    # Ask for the language's own script: the narration voice reads that, not romanized text.
    script_instruction = "" if data.language == "en-IN" else f" Write it in {language}'s native script, not in Latin letters."

    prompt = f"""
        Generate a joyful birthday song in simple {language}.{script_instruction}
        Make it a bit offensive, roasting, and rhyming using the given details. Try to use all of this information and give me a funny 12-line song. No need for chorus.
        Reply with only the 12 lines of the song, with no title or notes. Use these details:
        Full name and age: {name}
        If your friend was a color, what color would they be and why?: {color}
        Favorite hobby or something they do all the time: {hobby}
        Best buddy and a funny memory: {friend}
        Favorite food: {food}
        Dream travel destination: {place}
        Recent funny or happy moment: {memory}
        Quirky or adorable habit: {habit}
        Funny nickname: {nickname}
        Embarrassing moment they secretly enjoy: {wish}
    """

    result = post_to_sarvam(
        CHAT_API_URL,
        {
            "messages": [
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            "model": "sarvam-105b",
            "max_tokens": 4000,
            # Keep reasoning light so the token budget goes to the song, not
            # internal thinking (otherwise content can come back empty).
            "reasoning_effort": "low"
        },
        timeout=(10, 120),
    )
    content = result.get("choices", [{}])[0].get("message", {}).get("content")
    if not content:
        raise HTTPException(status_code=502, detail="The song came back empty — please try again.")

    print(content)
    return {"quotes": content}


# A plain function, not async: FastAPI runs it in a worker thread, so the
# blocking text-to-speech requests don't hold up the server.
@app.post("/narrate-song")
def narrate_song(data: Song):
    """Read the song aloud with Bulbul and return the audio as a WAV file."""
    require_api_key()

    pieces = split_for_tts(narration_text(data.song))
    if not pieces:
        raise HTTPException(status_code=400, detail="The song has no words to narrate.")

    clips = []
    for text in pieces:
        result = post_to_sarvam(
            TTS_API_URL,
            {
                "text": text,
                "language_code": data.language,
                "model": TTS_MODEL,
                "speaker": NARRATION_SPEAKERS[data.language],
            },
            timeout=(10, 60),
        )
        audios = result.get("audios") or []
        if not audios:
            raise HTTPException(status_code=502, detail="Bulbul returned no audio — please try again.")
        clips.append(base64.b64decode(audios[0]))

    try:
        audio = join_wav(clips)
    except ValueError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    return Response(content=audio, media_type="audio/wav")
