# Project Memory

This file is the durable handoff between sessions. Keep it concise. The approved spec is the source of truth.

## Current status

- Spec: approved 2026-12-14 (`spec/SPEC-weather-rag-chatbot.md`)
- Plan: `tasks/plan.md`; tasks: `tasks/todo.md`
- Phase: V1 implemented and running; daily automation not yet scheduled
- Next action: create the OpenCode automation for 06:00 `Africa/Tunis`, then keep the corpus fresh

## Approved decisions

- Streamlit chat UI; English, French, and Arabic end-to-end with Arabic RTL
- Three generated PDFs, one per language, committed under `data/source/`
- One FAISS index per language under `data/faiss_index/{en,fr,ar}` (gitignored)
- Real Open-Meteo data refreshed daily at 06:00 `Africa/Tunis`
- Locations: Tunis, Sousse, Sfax, Tozeur, Tabarka, Djerba, Jendouba
- `OPENROUTER_MODEL=nvidia/nemotron-3.5-lightning:free` (free tier; `google/gemma-4-26b-a4b-it:free` is also configured-able but was upstream rate-limited)
- Embeddings: `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`
- Daily job commits only PDFs + `data/manifest.json` and pushes `origin/main`
- Graphify outputs committed: `graphify-out/{graph.json,GRAPH_REPORT.md,graph.html,manifest.json}`
- `OPENROUTER_API_KEY` lives only in `.env` (gitignored)

## Architecture map

- `src/weather_rag/open_meteo.py` — fetch (429-aware retries), parse, 10-year normals
- `src/weather_rag/corpus.py` — locations, dataclasses, climate summaries
- `src/weather_rag/pdf_generator.py` — Jinja2 template + Playwright Chromium PDFs
- `src/weather_rag/ingest.py` — PyMuPDF chunking, FAISS save/load
- `src/weather_rag/rag.py` — retrieval, OpenRouter client, sources, rate-limit detection
- `src/weather_rag/prompts.py` — grounded prompts, refusal strings
- `src/weather_rag/i18n.py` — UI/report translations
- `app.py` — Streamlit chat UI
- `scripts/update_corpus.py` — fetch → render → manifest → indexes (atomic swap)
- `scripts/build_index.py` — rebuild indexes from committed PDFs
- `scripts/daily_update.ps1` — update → tests → commit PDFs/manifest → push

## Commands

```powershell
.\.venv\Scripts\Activate.ps1
python scripts/update_corpus.py
python scripts/build_index.py --reuse-pdfs
streamlit run app.py
pytest -q
ruff check .
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/daily_update.ps1
graphify . --update
graphify query "<question>"
```

## Known risks

- Default Python is 3.14 and `py -3.12` is broken; the venv is Python 3.13 at `.venv\Scripts\python.exe`.
- Open-Meteo returns 429 on bursts; the fetcher honors `Retry-After` and paces requests.
- OpenRouter free models are shared-pool: expect occasional 429s. The UI shows a localized rate-limit message.
- Playwright Chromium must be installed (`playwright install chromium`).
- The embedding model downloads on first index build.
- Graphify has no LLM backend key configured: the graph is AST/code-only, communities are unnamed.
- Git push uses the local credential helper (already working).

## Session log

### 2026-12-14 — V1 complete

- Implemented data layer, PDF rendering, ingestion, RAG, UI, scripts, and 24 offline tests.
- Generated the real corpus (12 pages per PDF) and built local indexes (en 20, fr 23, ar 19 chunks).
- Verified live answers in EN/FR/AR with citations, plus a Paris refusal.
- Verified `scripts/daily_update.ps1`: update, 24 tests pass, commit `chore: refresh Tunisia weather corpus 2026-12-14`, push to `main`.
- Built and committed the Graphify graph (278 nodes, 640 edges, 13 communities).
- Remaining: schedule the OpenCode automation at 06:00 `Africa/Tunis`.
- Scheduled automation `aut_2764e56820012skucTfJKc8okY` ("Tunisia weather corpus refresh"), cron `0 6 * * *`, tz `Africa/Tunis`, next run 2026-12-15 06:00 +01:00.
- Default chat model is `nvidia/nemotron-3.5-lightning:free`; switch `OPENROUTER_MODEL` in `.env` to use another OpenRouter chat model.
