# Bilingual Grounded RAG with Citations & Verification

Answer questions in English or an Indian language (Hindi, Tamil, Telugu, Bengali, Kannada, Malayalam, Marathi, Gujarati, Punjabi, or Odia) over a local text/markdown document with strict inline `[C#]` citations and deterministic grounding checks, using Sarvam's Chat Completions (`sarvam-105b`) and Translate (`mayura:v1`) APIs.

## Pipeline

1. **Chunk** the source document into overlapping numbered passages (`[C1]`, `[C2]`, ...).
2. **Translate the query** to English with `mayura:v1` when the user asks in a supported Indian language (chunked to respect the 1,000-character limit).
3. **Retrieve** the top-`k` passages using dependency-free BM25 lexical scoring.
4. **Generate** a strictly grounded JSON answer (`answer`, `citations`, `insufficient_context`) using `sarvam-105b` with `reasoning_effort=None`.
5. **Verify citations** deterministically: flag any unknown `[C#]` ID, confirm cited passages overlap the generated answer terms, and translate the grounded answer back into the user's language if needed.
6. **Save** the answer and verification report to `outputs/`.

## Setup

```bash
cd examples/bilingual_rag_citations
cp .env.example .env
# Add your real key to .env (never commit .env)
pip install -r requirements.txt
```

Get an API key from the [Sarvam AI dashboard](https://dashboard.sarvam.ai/) and read the full [Sarvam API docs](https://docs.sarvam.ai).

## Usage

Open `bilingual_rag_citations.ipynb` in Jupyter / VS Code and run all cells.

- By default, the notebook runs on a short built-in return-and-warranty policy document so it works immediately with no external files.
- To query your own document, drop a `.txt` or `.md` file in `sample_data/` and point `DOC_PATH` to it.
- Change `QUESTION` and `USER_LANGUAGE` (any BCP-47 `-IN` code in `SUPPORTED_LANGUAGES`) to test bilingual queries and out-of-scope refusals.

## Notes

- Zero vector-DB dependency is required; `retrieve_bm25()` can be swapped for a dense or hybrid retriever (e.g. Qdrant, FAISS, or pgvector) without changing the generation or verification steps.
- `reasoning_effort=None` is passed to `sarvam-105b` so reasoning tokens do not consume `max_tokens` and truncate the JSON output.
- Citation verification checks structural validity (cited IDs exist in the retrieved context) and lexical overlap as a lightweight guardrail; for production compliance pipelines, pair it with an NLI/faithfulness judge.

## Related Docs

- [Sarvam Chat Completions](https://docs.sarvam.ai/api-reference-docs/chat/completions)
- [Sarvam Text Translate](https://docs.sarvam.ai/api-reference-docs/text/translate)
- [Sarvam AI Docs](https://docs.sarvam.ai)
