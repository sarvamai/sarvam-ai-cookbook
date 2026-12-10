from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import requests
import json
from dotenv import load_dotenv
import os

# Load .env file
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

app = FastAPI()

templates = Jinja2Templates(directory="templates")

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
        )
        if _is_insufficient_quota_response(response):
            raise HTTPException(status_code=402, detail=INSUFFICIENT_CREDITS_MESSAGE)
        response.raise_for_status()
    except requests.exceptions.RequestException as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Sarvam API request failed: {exc}"
        ) from exc

    result = response.json()
    content = result.get("choices", [{}])[0].get("message", {}).get("content")
    if not content:
        return {"quotes": "The song came back empty — please try again."}

    print(content)
    return {"quotes": content}
