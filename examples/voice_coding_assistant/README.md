# 🎙️ Sarvam AI Voice Coding Assistant

An AI-powered Voice Coding Assistant built using Flask and Sarvam AI that converts voice or text prompts into clean production-ready code.

Users can speak or type their coding request in English or an Indian language, and the assistant generates executable code instantly.

---

## 🚀 Features

- 🎤 Voice to text using Saaras v4, in English and 22 Indian languages, detected automatically
- 🤖 AI-powered code generation using Sarvam AI
- 💻 Supports multiple languages, detected from the prompt or picked from a list:
  - Java
  - Python
  - C++
  - C#
  - JavaScript
  - TypeScript
  - Rust
  - PHP
  - Go
- 🧠 Clean architecture code generation
- 🎨 Modern UI inspired by VS Code
- 📋 Copy generated code easily
- 💾 Download generated code as a file named for its language, such as `main.py`
- ⚡ Fast and responsive

---

## 🖼️ Screenshots

### Main Interface
![Screenshot 1](screenshots/sc1.png)


### Voice Generation
![Screenshot 3](screenshots/sc3.png)

### Code Recording
![Screenshot 4](screenshots/sc4.png)

### Output View
![Screenshot 2](screenshots/sc2.png)


---

## ⚙️ Installation

### 1. Clone repository


git clone https://github.com/sarvamai/sarvam-ai-cookbook.git

cd examples

cd voice_coding_assistant


---

### 2. Install dependencies


pip install -r requirements.txt


---

### 3. Add Sarvam AI API key


cp .env.example .env


Open .env and set your key:


SARVAM_API_KEY=your-sarvam-api-key


---

### 4. Run application


python app.py


---

### 5. Open in browser


http://127.0.0.1:5000

Browsers allow microphone access only on `localhost`, `127.0.0.1` or HTTPS pages.


---

## 🧠 How it works

1. User speaks or types coding request
2. The browser records the voice and Saaras v4 converts it to text
3. Flask backend sends prompt to Sarvam AI
4. Sarvam AI generates production-ready code
5. Code is displayed in UI, ready to copy or download

Voice requests use the `codemix` mode, which keeps English words in Latin script
("मुझे Python में एक function चाहिए"), and pass programming terms as `keyterms` so that
names like "FastAPI" are recognised. The speech to text REST API accepts up to 30 seconds
of audio per request, so recording stops by itself just before that. Press the mic again
to add more to the prompt.

---

## 🛠️ Tech Stack

Frontend:
- HTML
- TailwindCSS
- JavaScript

Backend:
- Python
- Flask

AI:
- Sarvam 105B (code generation)
- Saaras v4 (speech to text)

---

## 🎯 Example Prompts


create spring boot rest api for user management

create fastapi crud application with postgres

create linked list in java

मुझे Python में एक function चाहिए जो CSV file पढ़े


---

## 🔒 Security Note

Never commit your API key publicly.

Use environment variables in production.

---

## 📦 requirements.txt


flask
sarvamai>=0.1.50
python-dotenv


---

## 🌟 Future Improvements

- Project generation
- Code execution
- VS Code extension

---

## 👨‍💻 Author

Built using Sarvam AI

---

## ⭐ If you like this project

Give it a star on GitHub ⭐