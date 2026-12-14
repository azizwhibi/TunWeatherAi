# TunWeatherAI

A multilingual, document-grounded weather chatbot for Tunisia. A daily pipeline pulls real weather data from Open-Meteo, generates English, French, and Arabic PDF reports, indexes them with FAISS, and lets users ask questions through a Streamlit UI. Answers are generated through the OpenRouter API and cite the PDF pages they use.

> Generated weather report — not an official meteorological publication.

## What it does

- Fetches current conditions, a 7-day forecast, and 10-year monthly climate normals for seven Tunisian locations.
- Generates three committed PDFs: `data/source/tunisia_weather_en.pdf`, `_fr.pdf`, and `_ar.pdf`.
- Builds one multilingual FAISS index per language.
- Answers questions in English, French, or Arabic with page citations.
- Refuses to answer from outside the retrieved PDF context.
- Refreshes the corpus daily at 06:00 `Africa/Tunis`, commits the new PDFs, and pushes to `origin/main`.
- Keeps a committed Graphify graph and `PROJECT_MEMORY.md` so new sessions can resume without reloading the whole repository.

## Locations

Tunis, Sousse, Sfax, Tozeur, Tabarka, Djerba, and Jendouba.

## Tech stack

- Python 3.11+ (tested on 3.13)
- LangChain
- FAISS (`faiss-cpu`)
- OpenRouter via `langchain-openai`
- `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` embeddings
- PyMuPDF PDF loading
- Playwright Chromium for HTML-to-PDF rendering
- Streamlit
- Open-Meteo for weather data
- Graphify for project navigation

## Quick start

```powershell
# 1. Create and activate a virtual environment
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies and the Chromium renderer
pip install -r requirements.txt
playwright install chromium

# 3. Configure secrets
Copy-Item .env.example .env
# Edit .env and add OPENROUTER_API_KEY

# 4. Build indexes from the committed PDFs (no network weather fetch)
python scripts/build_index.py --reuse-pdfs

# 5. Start the chatbot
streamlit run app.py
```

To fetch fresh weather data and regenerate the PDFs and indexes instead of step 4:

```powershell
python scripts/update_corpus.py
```

## Daily update

`scripts/daily_update.ps1` performs the full refresh:

1. Fetch Open-Meteo data and regenerate the three PDFs, manifest, and indexes.
2. Run the test suite.
3. Commit only the PDFs and `data/manifest.json`.
4. Push the current branch to `origin`.

Run it manually with:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/daily_update.ps1
```

An OpenCode automation runs the same script daily at 06:00 `Africa/Tunis`. The machine must be running for the job to fire. A missing `origin`, failed test, or failed push exits non-zero and is reported by the automation.

If the generated corpus has not changed, the script exits successfully without creating an empty commit.

## Project structure

```text
app.py                         Streamlit chat UI
src/weather_rag/
  config.py                    Environment settings and manifest checks
  corpus.py                    Locations, dataclasses, climate calculations
  open_meteo.py                Open-Meteo fetch, parsing, normals, fixtures
  pdf_generator.py             Jinja2 + Chromium PDF rendering
  ingest.py                    PDF loading, chunking, FAISS persistence
  prompts.py                   Grounded prompts and refusals
  rag.py                       Retrieval, OpenRouter client, sources
  i18n.py                      UI and report translations
templates/                     HTML report template and print CSS
scripts/
  update_corpus.py             Fetch + render + manifest + index
  build_index.py               Rebuild indexes from committed PDFs
  daily_update.ps1             Update, test, commit, push
data/source/                   Committed EN/FR/AR PDFs
data/manifest.json             Committed generation metadata
data/faiss_index/              Local FAISS indexes (gitignored)
data/cache/                    Raw Open-Meteo cache (gitignored)
tests/                         Offline pytest suite
graphify-out/                  Committed knowledge graph and report
PROJECT_MEMORY.md              Session handoff memory
AGENTS.md                      Agent workflow rules
```

## How answers are grounded

1. The selected language chooses one of three FAISS indexes.
2. The top 4 chunks are retrieved for the question.
3. The prompt includes only those chunks, the corpus generation timestamp, and the last 6 messages of conversation history.
4. The OpenRouter model is instructed to answer in the selected language, cite pages as `[p. N]`, and refuse when the context is insufficient.
5. The UI shows the answer and an expandable Sources list.

The app does not call Open-Meteo per question. It reads the daily generated PDF corpus.

## Context management: Graphify + project memory

The project is designed for a 200k-token context window and session switching.

- `graphify-out/graph.json` and `graphify-out/GRAPH_REPORT.md` are committed.
- `PROJECT_MEMORY.md` records decisions, status, commands, and the next action.
- `AGENTS.md` tells a new session to read memory, query the graph, and open only the cited files.
- Generated PDFs, indexes, and caches are deliberately excluded from graph extraction.

Useful commands:

```powershell
graphify query "How does the retrieval pipeline work?"
graphify explain "RAGService"
graphify . --update
```

If Graphify is unavailable, fall back to targeted `grep`/`glob` and record the limitation in `PROJECT_MEMORY.md`.

## Testing

```powershell
pytest -q
ruff check .
```

The test suite is offline:

- Open-Meteo responses come from checked-in fixtures.
- Embeddings use a deterministic fake in ingest tests.
- The LLM is mocked in RAG tests.
- PDF tests render with Chromium and verify all three languages, including Arabic text extraction.
- `update_corpus.py --dry-run --skip-index` writes PDFs and a manifest from fixtures.

Live OpenRouter testing is manual. Add a real key to `.env`, run the app, and ask in each language:

- “What is the best month to visit Tozeur?”
- “How much rain does Tabarka get in winter?”
- “What is the weather in Jendouba?”
- “What is the weather in Paris?” (must be refused)

## Configuration

Copy `.env.example` to `.env`. Important variables:

| Variable | Default | Purpose |
|---|---|---|
| `OPENROUTER_API_KEY` | empty | Required for chat |
| `OPENROUTER_MODEL` | `nvidia/nemotron-3.5-lightning:free` | Chat model |
| `EMBEDDING_MODEL` | `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` | Local embeddings |
| `RETRIEVAL_K` | `4` | Chunks retrieved per question |
| `UPDATE_TIMEZONE` | `Africa/Tunis` | Corpus timestamp and daily schedule |
| `MAX_DATA_AGE_HOURS` | `36` | Stale-corpus warning threshold |
| `GIT_REMOTE` | `origin` | Push target |

Paths in `.env` are resolved relative to the project root unless absolute.

## Data source and attribution

Weather data comes from [Open-Meteo](https://open-meteo.com/) forecast and historical APIs. Open-Meteo’s free API is intended for non-commercial use; review its current terms and attribution requirements before commercial use.

The generated PDFs are for demonstration and general information. They are not official meteorological publications and must not be used for safety-critical decisions.

## Troubleshooting

- **`OPENROUTER_API_KEY is not set`** — add the key to `.env` and restart Streamlit.
- **Missing FAISS index** — run `python scripts/build_index.py --reuse-pdfs` or `python scripts/update_corpus.py`.
- **Playwright Chromium error** — run `playwright install chromium`.
- **No `origin` remote** — add one with `git remote add origin https://github.com/azizwhibi/TunWeatherAi.git`.
- **Push authentication failure** — configure Git credentials locally; never store tokens in the repository.
- **Arabic text looks reversed** — run `pytest -q tests/test_pdf_generator.py` and inspect the extraction failure before changing the template.
