from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import requests
from dotenv import load_dotenv
import os
from pathlib import Path

# Load .env file
load_dotenv()
SARVAM_API_KEY = os.getenv("SARVAM_API_KEY")

app = FastAPI()

BASE_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

# Enable CORS
allowed_origins_env = os.getenv(
    "CORS_ALLOWED_ORIGINS",
    "http://localhost:3000,http://127.0.0.1:3000,http://localhost:8000,http://127.0.0.1:8000"
)
allowed_origins = [origin.strip() for origin in allowed_origins_env.split(",") if origin.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

# Input model
class UserAnswers(BaseModel):
    answers: list[str] = Field(..., min_length=10, max_length=10)

@app.post("/generate-song")
async def generate_song(data: UserAnswers):
    if not SARVAM_API_KEY:
        raise HTTPException(
            status_code=500,
            detail="SARVAM_API_KEY is not configured. Set it in your environment or .env file."
        )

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

    prompt = f"""
        Generate a joyful birthday song in simple English.
        Make it a bit offensive, roasting, and rhyming using the given details. Try to use all of this information and give me a funny 12-line song. No need for chorus:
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

    try:
        response = requests.post(
            "https://api.sarvam.ai/v1/chat/completions",
            headers={
                "api-subscription-key": SARVAM_API_KEY
            },
            json={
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
        # HTTP 402 means the account is out of credits; retrying won't help.
        if response.status_code == 402:
            raise HTTPException(
                status_code=402,
                detail="Your Sarvam API credits are exhausted. "
                "Add credits at https://indus.sarvam.ai and try again.",
            )
        response.raise_for_status()
    except requests.exceptions.RequestException as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Sarvam API request failed: {exc}"
        ) from exc

    result = response.json()
    choices = result.get("choices") or [{}]
    content = choices[0].get("message", {}).get("content")
    if not content:
        return {"quotes": "The song came back empty — please try again."}

    print(content)
    return {"quotes": content}
