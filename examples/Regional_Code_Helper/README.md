# AI Coding Assistant for Indian Students

A powerful AI-powered coding assistant designed to support students in regional colleges and schools across India. Built using Sarvam AI's advanced language models, it provides comprehensive programming help in multiple Indian languages and English.

## Features

- 📚 Explain programming concepts in simple, clear language
- 🐛 Debug code snippets with detailed explanations
- 💻 Provide code samples with step-by-step explanations
- 🌐 Support for multiple Indian languages
- 🎯 Interactive web interface that shows each answer as it is written
- 🔄 Context-aware assistance: ask follow-up questions about an answer, and the conversation so far is sent with each one

## Getting Started

### Prerequisites

- Python 3.9 or higher
- A Sarvam AI API key
- Internet connection

### Getting Your API Key

1. Visit [Sarvam AI Dashboard](https://dashboard.sarvam.ai/)
2. Sign up for a new account
3. Get 1,000 free credits upon signup
4. Navigate to the API Keys section to generate your key

## Installation

1. Clone this repository and go to this example:

```bash
git clone https://github.com/sarvamai/sarvam-ai-cookbook.git
cd sarvam-ai-cookbook/examples/Regional_Code_Helper
```

2. Install the required dependencies:

```bash
pip install -r requirements.txt
```

3. Create a `.env` file in this folder and add your Sarvam API key:

```bash
SARVAM_API_KEY=your_api_key_here
```

## Running the Application

1. Start the Streamlit application:
   ```bash
   streamlit run coding_assistant.py
   ```
2. Open your web browser and navigate to the URL shown in the terminal (usually http://localhost:8501)

## Usage

1. Select your preferred language from the dropdown menu
2. Choose the feature you want to use:
   - Explain a Concept: Get explanations of programming concepts
   - Debug Code: Get help with debugging your code
   - Get Code Sample: Request code samples for specific topics
3. Enter your question and click the button. A "Thinking..." spinner shows while the model reasons, then the answer appears as it is written.
4. Ask follow-up questions in the box at the bottom of the page, such as "Explain step 2 again" or "What happens if the list is empty?". Follow-ups are answered in the language selected at the time.
5. To start over, enter a new question and click the button again. Each feature keeps its own conversation while the page is open.

## How It Works

- Answers come from `sarvam-105b` through the `sarvamai` SDK, with `stream=True`. The model reasons before it answers and streams that reasoning as `reasoning_content`, which the app doesn't show; the answer itself arrives as `content`.
- The conversation is kept in Streamlit's session state. Each follow-up is sent with the system prompt and every earlier question and answer, so the model knows what "it" or "step 2" refers to. A request that fails is not added, so it is never sent again without an answer.
- If an answer reaches the length limit (`finish_reason` is `length`), a note says it may be cut off, and you can ask for the rest as a follow-up.
- `coding_assistant.py` is the Streamlit app, `conversation.py` builds the prompts and reads the streamed answer, and `config.py` holds the API key, languages and system prompts.

## Supported Languages

- English (en)
- Hindi (hi)
- Tamil (ta)
- Telugu (te)
- Bengali (bn)
- Kannada (kn)

## Additional Resources

- **Documentation**: [docs.sarvam.ai](https://docs.sarvam.ai/)
- **Community**: [Join the Discord Community](https://discord.gg/hTuVuPNF)
- **API Dashboard**: [dashboard.sarvam.ai](https://dashboard.sarvam.ai/)

## License

This project is licensed under the MIT License - see the LICENSE file for details.
