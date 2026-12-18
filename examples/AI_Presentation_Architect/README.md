# AI Presentation Architect

This project is a web-based application built with Streamlit that uses Sarvam AI's language models to automatically generate complete, multilingual PowerPoint presentations from a single topic.

Users can input a topic, choose a target language from a list of supported Indian languages, and receive a downloadable `.pptx` file containing generated slides with translated content and audio narration.

## Features

- **Interactive Web UI:** A user-friendly interface built with Streamlit.
- **AI-Powered Content Generation:** Uses Sarvam's Chat API to generate relevant titles and bullet points for each slide.
- **Multilingual Translation:** Leverages Sarvam's Translate API to convert the entire presentation into 8 supported languages.
- **Automated PowerPoint Creation:** Uses the `python-pptx` library to dynamically build a downloadable `.pptx` file.
- **Text-to-Speech Narration:** Sarvam's Bulbul text-to-speech reads each slide aloud in the selected language. The audio is embedded in the `.pptx`, so it travels with the file.

## ⚙️ How to Run

### 1. Prerequisites
- Python 3.9+
- A Sarvam AI API Key (get one from the [Sarvam AI Dashboard](https://dashboard.sarvam.ai/))

### 2. Installation
Clone the repository and install the necessary dependencies.

```bash
# Install required libraries
pip install -r requirements.txt
```

### 3. Run the app

```bash
streamlit run app.py
```

Enter your API key and a topic, choose a language and the number of slides, and click **Build My Presentation**.

## Slide narration

With **Narrate each slide** ticked (the default), the app reads each content slide aloud with `bulbul:v4-flash`: first the slide title, then each bullet point, in the presentation's language.

- In the downloaded `.pptx`, each narrated slide has a speaker icon in its bottom-right corner. Click it to play the narration.
- On the download page, **Listen to the narration** plays each slide's audio, so you can check it before opening the file.
- Each language has its own voice, set in `NARRATION_SPEAKERS` in `narration.py`. To change one, pick a Bulbul v4 Flash voice for that language from the [voices list](https://docs.sarvam.ai/api-reference-docs/api-guides-tutorials/text-to-speech/voices).
- Narration makes one text-to-speech request per slide. A slide with more than 2,500 characters, the limit for one request, is read in several requests and the audio is joined. Untick **Narrate each slide** to build the presentation without audio.

`python-pptx` has no API for audio, so `slide_audio.py` adds the speaker icon with `python-pptx` and links the audio to it with the same XML that PowerPoint writes when you insert an audio file.

