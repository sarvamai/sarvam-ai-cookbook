# 🎂 Birthday Song Generator (FastAPI + SarvamAI)

A quirky, fun project where you can generate a **custom birthday song** for your friend — a little roasting, totally rhyming, and full of heart ❤️🎶

Built with:
- 🧠 [SarvamAI](https://sarvam.ai/) (Indian LLMs FTW 🇮🇳)
- ⚡ FastAPI for backend
- 🌐 HTML + JS frontend
- 🎨 Styled for joy

---

## 🔍 What It Does

1. Asks you 10 fun questions about your friend (name, hobby, fav food, quirky habits, etc.)
2. Lets you pick the song's language: English, Bengali, Gujarati, Hindi, Kannada, Marathi, Punjabi, Tamil or Telugu.
3. Uses those answers to generate a **12-line personalized birthday song** in that language using SarvamAI's `sarvam-105b` model.
4. Displays the song in a colorful UI ready to sing, screenshot, or roast! 🥳
5. Narrates the song with Sarvam's Bulbul text-to-speech (`bulbul:v4-flash`), so you can play it in the browser or download it as a WAV file.

---

## 🛠️ How It Works

- FastAPI handles routing and API interaction.
- Frontend sends the 10 responses and the chosen language to the `/generate-song` POST endpoint.
- Backend crafts a prompt for SarvamAI and fetches the song.
- Frontend then sends the song to the `/narrate-song` POST endpoint, which reads it aloud with Bulbul and returns WAV audio.
- The result is rendered beautifully in your browser, with a player for the narration.

---

## ▶️ Run It

```bash
cd examples/Birthday_Song_Generator/backend
pip install -r requirements.txt
export SARVAM_API_KEY=your-sarvam-api-key   # or put it in a .env file next to main.py
uvicorn main:app --reload
```

Then open http://127.0.0.1:8000.

---

## 🔊 Languages and Narration

- The song is written in the language you pick, in that language's own script, and read aloud by a voice made for that language.
- Each language's voice is set in `NARRATION_SPEAKERS` in `backend/song_narration.py`. To change one, pick another Bulbul v4 Flash voice for that language from the [voices list](https://docs.sarvam.ai/api-reference-docs/api-guides-tutorials/text-to-speech/voices).
- Malayalam and Odia are not offered yet, because Bulbul v4 Flash has no voices for them.
- Markdown such as `**bold**` or numbered lines is dropped before the song is read aloud. One text-to-speech request reads up to 2,500 characters, so a longer song is read in several requests and the audio is joined.
- Untick **Narrate the song** to get only the lyrics. No text-to-speech request is made.

---

##  Demo Screenshots – Birthday Song Generator

### 🧾 User Input Form
![Input Form](./backend/screenshots/inputs.jpeg)

### 🎵 Generated Birthday Song Output
![Song Output](./backend/screenshots/output.jpeg)
