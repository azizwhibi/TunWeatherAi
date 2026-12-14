# Implementation Plan — Tunisia Weather RAG Chatbot V1

Spec: `spec/SPEC-weather-rag-chatbot.md`

## Approach

Build the system in vertical slices: bootstrap and context tooling first, then data, PDFs, indexing, RAG, UI, update orchestration, real corpus generation, automation, and finally the committed Graphify graph.

Python 3.13 will be used for the project virtual environment because the default system Python is 3.14, `py -3.12` is broken on this machine, and binary wheels for PyTorch/FAISS are available on 3.13.

## Components and Order

1. **Bootstrap and context layer**
   - Initialize Git, add `origin`, configure `main`.
   - Add `.gitignore`, `.env.example`, `requirements.txt`, `AGENTS.md`, `PROJECT_MEMORY.md`, `tasks/`.
   - Verify the repository can commit and push.

2. **Data layer**
   - Define locations (7, including Jendouba), weather dataclasses, weather-code labels, and climate calculations.
   - Implement Open-Meteo forecast/archive fetching with retries, timeouts, raw-response caching, and fixture loading.
   - Add offline fixtures and unit tests.

3. **PDF generation**
   - Build the Jinja2 report template and print CSS for EN/FR/AR and RTL Arabic.
   - Render PDFs with Playwright Chromium, including per-page footer, timestamp, and attribution.
   - Test page count, figures consistency, Jendouba presence, and Arabic text extraction.

4. **Indexing**
   - Load PDFs with `PyMuPDFLoader`, split with metadata, embed with the multilingual model, and persist per-language FAISS indexes.
   - Test with a deterministic fake embedding model so tests stay offline.

5. **RAG service**
   - Build prompts, OpenRouter `ChatOpenAI` client, history handling, citations, refusal behavior, and stale checks.
   - Test prompt construction and source formatting with a mocked chat model.

6. **Streamlit UI**
   - Add language selector, RTL support, banner, stale warning, chat history, sources, clear-chat, and configuration errors.
   - Verify import without an API key.

7. **Corpus update orchestration**
   - Implement `update_corpus.py` with fetch, render, manifest, atomic swap, `--dry-run`, and `--skip-index`.
   - Implement `build_index.py`.
   - Test dry-run output and failure isolation.

8. **Real corpus and indexes**
   - Fetch live Open-Meteo data.
   - Generate and commit the three PDFs and manifest.
   - Build the three FAISS indexes locally (gitignored).

9. **Daily automation**
   - Implement `daily_update.ps1` with tests, commit, push, and clear failures.
   - Create the OpenCode automation at 06:00 `Africa/Tunis`.
   - Verify with a manual run and a scheduled-run check.

10. **Context graph and handoff**
    - Build Graphify on the completed codebase, excluding the PDF corpus, indexes, and caches.
    - Commit `graphify-out/graph.json`, `GRAPH_REPORT.md`, and `graph.html`.
    - Update `PROJECT_MEMORY.md` with final status, commands, and next actions.
    - Push the final commit to `origin/main`.

## Risks and Mitigations

| Risk | Mitigation |
|---|---|
| Python 3.14 wheel gaps for torch/FAISS | Use Python 3.13 for `.venv` |
| Playwright browser missing | Run `playwright install chromium`; clear error in PDF generator |
| Embedding model download is slow or blocked | Cache model; tests use fake embeddings; real index build is separate |
| Open-Meteo rate limits/timeouts | Retries, timeout, raw cache, atomic update; preserve previous corpus on failure |
| Arabic text extraction reversed/mojibake | Chromium PDF generation + PyMuPDF extraction test |
| Git push credentials unavailable | Run `git push` early; surface authentication failure clearly |
| No OpenRouter key in environment | App shows config message; tests mock the LLM; document manual check |
| Graphify includes generated PDFs | Scope graph to code/docs paths or exclude data during extraction |

## Verification Checkpoints

- After data layer: `pytest -q tests/test_open_meteo.py`
- After PDFs: `pytest -q tests/test_pdf_generator.py`
- After indexing/RAG/UI: `pytest -q tests/test_ingest.py tests/test_rag.py tests/test_app_import.py`
- After update orchestration: `pytest -q tests/test_update_corpus.py`
- Full suite: `pytest -q`
- Lint: `ruff check .`
- Real corpus: all three PDFs exist, manifest exists, indexes load
- Git: clean working tree after final commit and `git push origin main`
- Graph: `graphify query "How does the retrieval pipeline work?"` returns relevant nodes
