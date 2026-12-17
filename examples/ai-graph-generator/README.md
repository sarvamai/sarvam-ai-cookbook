## AI Graph Generator
An intelligent graph and chart generator that transforms natural language prompts into visual representations using Sarvam AI and Matplotlib. The model returns a structured JSON chart specification, which is validated before trusted rendering functions create the image. Model output is never executed as Python code.

### ✨ Features
- Safe Structured Output: Converts natural-language prompts into a validated JSON chart specification.
- 🌐 Multilingual: Prompt in English **or an Indian language** (Hindi, Tamil, Telugu, Kannada, Malayalam, Bengali, Gujarati, Punjabi, Odia). When you prompt in an Indic language, the chart's title and labels are rendered **in that language and script**.
- Diverse Chart Types: Supports the generation of bar, line, pie, scatter, stacked-bar and area charts.
- AI-Powered Understanding: Leverages the Sarvam AI API to accurately interpret user intent.
- Strict Validation: Rejects unsupported chart types, malformed colors, non-numeric data, and inconsistent label/value lengths.

> **Note on fonts:** Rendering Indic-language labels needs a font that supports the script. Most systems already have one (e.g. **Nirmala UI** on Windows). On Linux/macOS install the matching **Noto Sans** font (e.g. `Noto Sans Devanagari`) if labels appear as boxes; the app auto-detects an available font and falls back to English labels if none is found.

### 🚀 Getting Started

**Prerequisites**
Before you begin, ensure you have:

- Python 3.9 or newer installed.
- A valid Sarvam AI API key.

**Installation**

```
git clone https://github.com/sarvamai/sarvam-ai-cookbook.git
cd sarvam-ai-cookbook/examples/ai-graph-generator
pip install -r requirements.txt
```

**Configure your API key:**

```
cp .env.example .env
Open .env and add your SARVAM_API_KEY.
```

**Run the app:**

```
streamlit run chart.py
```

### 📌 Example Prompts

Here are some examples of prompts you can use:

"Create a bar chart showing sales data for different products"

"Generate a line plot showing temperature trends over time"

"Make a scatter plot showing height vs weight"

"Create a pie chart showing market share of companies"

### 🖼️ Example Output

The app renders the chart in memory and displays it alongside the validated JSON specification. No generated Python is executed and no local chart file is written.

### 📦 Files Included

```
ai-graph-generator/
├── chart.py               # Streamlit UI and Sarvam API integration.
├── chart_spec.py          # Strict JSON validation and trusted Matplotlib renderers.
├── .env.example           # Template file for your Sarvam API key.
├── requirements.txt       # Lists all Python dependencies.
├── README.md              # This documentation file.
└── sample-chart.png       # An optional sample chart output.
```

### 📚 Additional Resources

Sarvam Docs: docs.sarvam.ai

Sarvam API Dashboard: dashboard.sarvam.ai

Join Sarvam Discord: discord.gg/hTuVuPNF

### 🪪 License

This project is released under the MIT License. Feel free to use, extend, and contribute back!
