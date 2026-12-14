# Project Memory

This file is the durable handoff between sessions. Keep it concise. The approved spec is the source of truth.

## Current status

- Spec: approved 2026-12-14 (`spec/SPEC-weather-rag-chatbot.md`)
- Plan: `tasks/plan.md`
- Tasks: `tasks/todo.md`
- Phase: implementation starting
- Next action: bootstrap repository, then build data layer

## Approved decisions

- Streamlit chat UI
- English, French, and Arabic end-to-end
- Three PDFs, one per language, committed
- Separate FAISS index per language
- Real data from Open-Meteo, refreshed daily at 06:00 `Africa/Tunis`
- Locations: Tunis, Sousse, Sfax, Tozeur, Tabarka, Djerba, Jendouba
- OpenRouter default model: `openai/gpt-4o-mini`
- Local multilingual embeddings: `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`
- Daily job commits and pushes to `origin/main`
- Git remote: `https://github.com/azizwhibi/TunWeatherAi.git`
- Graphify outputs, including `graph.html`, are committed
- Project memory is `PROJECT_MEMORY.md`

## Architecture map

- `src/weather_rag/open_meteo.py` — Open-Meteo fetch, parse, cache
- `src/weather_rag/corpus.py` — data model and climate calculations
- `src/weather_rag/pdf_generator.py` — HTML + Chromium PDF rendering
- `src/weather_rag/ingest.py` — PDF chunking and FAISS persistence
- `src/weather_rag/rag.py` — retrieval, prompts, OpenRouter chain
- `src/weather_rag/i18n.py` — UI/report translations
- `app.py` — Streamlit UI
- `scripts/update_corpus.py` — daily corpus pipeline
- `scripts/build_index.py` — rebuild indexes from PDFs
- `scripts/daily_update.ps1` — update, test, commit, push

## Commands

```powershell
.\.venv\Scripts\Activate.ps1
python scripts/update_corpus.py
python scripts/build_index.py --reuse-pdfs
streamlit run app.py
pytest -q
ruff check .
graphify query "<question>"
```

## Known risks

- Python 3.14 is the default and `py -3.12` is broken; the project venv is Python 3.13 at `.venv\Scripts\python.exe`.
- Playwright Chromium must be installed with `playwright install chromium`.
- The embedding model downloads on first index build.
- Live OpenRouter testing requires `OPENROUTER_API_KEY`.
- Git push requires local credentials.
- Arabic PDF extraction must be verified after each template change.

## Session log

### 2026-12-14 — bootstrap

- Approved spec revision 3.
- Created plan and task list.
- Initialized Git, added `origin`.
- No feature code yet.
- Next: create venv, install dependencies, implement data layer.
