# Task List — Tunisia Weather RAG Chatbot V1

## Phase 1 — Bootstrap

- [x] Task 1.1: Initialize Git repository, add `origin`, and create the project skeleton
  - Acceptance: `main` branch exists, `origin` points to `https://github.com/azizwhibi/TunWeatherAi.git`, and the spec/plan/todo files are present
  - Verify: `git remote -v`, `git status`
  - Files: `.gitignore`, `.env.example`, `requirements.txt`, `AGENTS.md`, `PROJECT_MEMORY.md`, `spec/`, `tasks/`

- [x] Task 1.2: Create the Python 3.13 virtual environment and install dependencies
  - Acceptance: `.venv` imports LangChain, FAISS, Streamlit, Playwright, PyMuPDF, and pytest
  - Verify: `.\.venv\Scripts\python.exe -c "import langchain, faiss, streamlit, fitz, playwright, pytest"`
  - Files: `.venv/` (gitignored)

## Phase 2 — Data Layer

- [x] Task 2.1: Implement corpus data model and locations
  - Acceptance: seven locations including Jendouba; weather-code labels in EN/FR/AR; climate summary and best-month calculations
  - Verify: `pytest -q tests/test_open_meteo.py`
  - Files: `src/weather_rag/corpus.py`, `src/weather_rag/i18n.py`

- [x] Task 2.2: Implement Open-Meteo fetching, parsing, caching, and fixtures
  - Acceptance: forecast and archive payloads parse into the dataset; retries/timeouts work; offline fixtures load
  - Verify: `pytest -q tests/test_open_meteo.py`
  - Files: `src/weather_rag/open_meteo.py`, `tests/fixtures/open_meteo_forecast.json`, `tests/fixtures/open_meteo_archive.json`, `tests/test_open_meteo.py`

## Phase 3 — PDF Corpus

- [x] Task 3.1: Build multilingual report template and print CSS
  - Acceptance: EN/FR/AR sections, RTL rules, tables, footer, disclaimer, and source attribution render from one dataset
  - Verify: `pytest -q tests/test_pdf_generator.py`
  - Files: `templates/corpus.html.j2`, `templates/style.css`, `src/weather_rag/pdf_generator.py`

- [x] Task 3.2: Render three PDFs with Playwright Chromium
  - Acceptance: each PDF has at least six pages, includes Jendouba, timestamp, attribution, and consistent numbers; Arabic extraction is correct
  - Verify: `pytest -q tests/test_pdf_generator.py`
  - Files: `src/weather_rag/pdf_generator.py`, `tests/test_pdf_generator.py`

## Phase 4 — Indexing and RAG

- [x] Task 4.1: Implement PDF ingestion and FAISS persistence
  - Acceptance: chunks carry source/page/language/chunk_id metadata; per-language index save/load round-trip works
  - Verify: `pytest -q tests/test_ingest.py`
  - Files: `src/weather_rag/ingest.py`, `tests/test_ingest.py`

- [x] Task 4.2: Implement prompts and RAG service
  - Acceptance: grounded prompt in EN/FR/AR, OpenRouter client, citations, refusal, history, stale check; tests use a mocked LLM
  - Verify: `pytest -q tests/test_rag.py`
  - Files: `src/weather_rag/prompts.py`, `src/weather_rag/rag.py`, `tests/test_rag.py`

## Phase 5 — UI and Orchestration

- [x] Task 5.1: Implement Streamlit chat UI
  - Acceptance: language selector, RTL Arabic, banner, stale warning, sources, clear chat, friendly missing-key/index errors
  - Verify: `pytest -q tests/test_app_import.py`
  - Files: `app.py`, `tests/test_app_import.py`

- [x] Task 5.2: Implement `update_corpus.py` and `build_index.py`
  - Acceptance: dry-run writes PDFs/manifest atomically; failed update preserves previous artifacts; real run builds indexes
  - Verify: `pytest -q tests/test_update_corpus.py`
  - Files: `scripts/update_corpus.py`, `scripts/build_index.py`, `tests/test_update_corpus.py`

## Phase 6 — Real Corpus, Automation, and Context

- [x] Task 6.1: Fetch live Open-Meteo data, generate real PDFs/manifest, build indexes
  - Acceptance: three committed PDFs, manifest, seven locations, Arabic extraction verified; indexes local only
  - Verify: `python scripts/update_corpus.py`, `pytest -q`
  - Files: `data/source/*.pdf`, `data/manifest.json`

- [x] Task 6.2: Implement daily update script and schedule automation
  - Acceptance: script runs update, tests, commit, push; fails clearly without remote/push; automation scheduled at 06:00 `Africa/Tunis`
  - Verify: manual `powershell -File scripts/daily_update.ps1`; automation list shows next run
  - Files: `scripts/daily_update.ps1`

- [ ] Task 6.3: Build and commit Graphify graph; finalize project memory and push
  - Acceptance: graph committed and queryable; `PROJECT_MEMORY.md` current; full suite and lint pass; `origin/main` up to date
  - Verify: `graphify query "How does the retrieval pipeline work?"`, `pytest -q`, `git status`, `git push origin main`
  - Files: `graphify-out/graph.json`, `graphify-out/GRAPH_REPORT.md`, `graphify-out/graph.html`, `PROJECT_MEMORY.md`, `README.md`
