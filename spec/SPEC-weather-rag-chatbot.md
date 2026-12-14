# Spec: Tunisia Weather RAG Chatbot — V1

Status: approved — 2026-12-14 (revision 3)

> Revision note: this version adds Jendouba, requires the daily job to push to a Git remote, and adds a context-management layer using Graphify plus a versioned project memory file so work can resume across 200k-token sessions.

## Scope Check

This is one capability: a document-grounded, multilingual weather chatbot with a daily-refreshed corpus. The data fetcher, PDF renderer, index builder, retrieval layer, scheduler, chat UI, and context-management workflow are components of that capability, not independently shippable modules. No capability map is required.

## Objective

Build a local demo chatbot that answers questions about weather and climate in Tunisia using **only** a generated PDF corpus refreshed daily from the Open-Meteo API. The corpus is indexed with FAISS, retrieved through LangChain, and answered by a model called through the OpenRouter API.

The chatbot must:

- Support **English, French, and Arabic** in the UI, the corpus, and the answers.
- Answer questions about current conditions, the 7-day forecast, regional climates, monthly normals, rainfall, wind, and travel timing.
- Cite the PDF page(s) used for each answer.
- Show the corpus generation timestamp and attribute the data to Open-Meteo.
- Refuse or state that it does not know when the answer is not present in the corpus.
- Preserve conversation context across turns in a single session.
- Warn when the committed corpus is stale.

The development workflow must also:

- Keep the project queryable through a persistent Graphify knowledge graph.
- Keep a versioned `PROJECT_MEMORY.md` with decisions, status, and next actions.
- Allow a new session to resume without re-reading the whole repository or relying on a full previous chat transcript.

**Primary user:** a developer or reviewer running the project locally to evaluate a LangChain + FAISS + OpenRouter RAG implementation.

**Success looks like:** the user provides an OpenRouter key, runs the update/index command, starts Streamlit, selects a language, and holds a grounded conversation with page citations. A fresh session can read `PROJECT_MEMORY.md`, query the graph, and continue without loading the entire codebase.

## Assumptions

1. Python 3.11+ is available on Windows; commands are documented for PowerShell.
2. The UI is a **Streamlit** chat app. A CLI chat interface is not part of V1.
3. English, French, and Arabic are supported end-to-end. Each language gets its own PDF and its own FAISS index.
4. The daily data source is **Open-Meteo**, which is free for non-commercial use and requires no API key. The generated documents contain real Open-Meteo data, not invented weather figures.
5. OpenRouter supplies the chat model. The default is `nvidia/nemotron-3.5-lightning:free`, configurable through `OPENROUTER_MODEL`; the chosen model must handle English, French, and Arabic.
6. Embeddings run locally via `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, configurable through `EMBEDDING_MODEL`.
7. PDFs are rendered from HTML templates through Playwright’s bundled Chromium so Arabic shaping and Unicode text extraction work reliably on Windows.
8. The three generated PDFs and the manifest are committed. FAISS indexes, API caches, and raw API responses are gitignored.
9. The daily update runs through an **OpenCode automation** shell action at **06:00 Africa/Tunis**. It commits the refreshed corpus and **pushes to the configured Git remote**. The machine must be running for the job to fire; missed runs are reported, not silently backfilled.
10. The project directory becomes a Git repository with a configured `origin` remote. The remote URL and credentials are supplied by the user and are never stored in the repository.
11. V1 covers seven locations: Tunis, Sousse, Sfax, Tozeur, Tabarka, Djerba, and **Jendouba**.
12. Open-Meteo’s current terms and attribution requirements must be checked before any commercial use.
13. Graphify is used for codebase navigation, not as a replacement for the RAG corpus. The generated PDFs are excluded from graph extraction because they are the chatbot’s data, not developer context.
14. “Memory” means a versioned `PROJECT_MEMORY.md` plus the committed Graphify outputs. No external memory service is required for V1.

## Tech Stack

| Concern | Choice |
|---|---|
| Language | Python 3.11+ |
| RAG orchestration | LangChain |
| PDF loading | `PyMuPDFLoader` from `langchain-community` |
| Chunking | `RecursiveCharacterTextSplitter` |
| Embeddings | `langchain-huggingface` + `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` |
| Vector store | FAISS (`faiss-cpu`) |
| LLM access | OpenRouter OpenAI-compatible API via `langchain-openai.ChatOpenAI` |
| Weather data | Open-Meteo forecast and historical APIs |
| HTTP client | `httpx` with retries and timeouts |
| PDF generation | Jinja2 HTML templates rendered to PDF by Playwright Chromium |
| UI | Streamlit |
| Configuration | `python-dotenv` + environment variables |
| Context graph | Graphify (`graphify-out/`) |
| Project memory | Versioned `PROJECT_MEMORY.md` + `AGENTS.md` |
| Tests | pytest |
| Lint/format | Ruff (optional but documented) |

## Commands

```powershell
# Setup
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
playwright install chromium
Copy-Item .env.example .env
# Add OPENROUTER_API_KEY to .env
# Configure the Git remote: git remote add origin <url>

# Fetch Open-Meteo data, regenerate the three PDFs, and build the three indexes
python scripts/update_corpus.py

# Rebuild indexes from committed PDFs without fetching new data
python scripts/build_index.py --reuse-pdfs

# Run the chatbot
streamlit run app.py

# Build or update the project graph
graphify .
graphify . --update
graphify query "How does the retrieval pipeline work?"

# Tests
pytest -q

# Lint
ruff check .
```

`scripts/update_corpus.py` must be idempotent:

- Fetch forecast and historical data for the seven locations.
- Write a timestamped raw-response cache under `data/cache/` (gitignored).
- Render `data/source/tunisia_weather_en.pdf`, `..._fr.pdf`, and `..._ar.pdf`.
- Write `data/manifest.json` with generation time, source attribution, language list, input hash, and PDF SHA-256 hashes.
- Build all three FAISS indexes.
- On a fetch or render failure, leave the previous PDFs and indexes untouched and exit non-zero with a clear message.
- Support `--dry-run` using a checked-in fixture for offline testing.
- Support `--skip-index` when only the PDFs and manifest are needed.

`scripts/build_index.py` must:

- Build one index per language from the committed PDFs.
- Fail clearly if a PDF is missing.
- Not require an OpenRouter key.

## Project Structure

```text
.
├── app.py                         # Streamlit chat UI
├── AGENTS.md                      # Agent entry point: graphify + memory rules
├── PROJECT_MEMORY.md              # Versioned decisions, status, and handoff notes
├── src/weather_rag/
│   ├── __init__.py
│   ├── config.py                  # Env loading and validated settings
│   ├── open_meteo.py              # Fetch, retry, parse, and normalize Open-Meteo data
│   ├── corpus.py                  # Language-neutral data model and climate calculations
│   ├── pdf_generator.py           # Jinja2 + Playwright HTML-to-PDF rendering
│   ├── ingest.py                  # PDF loading, chunking, embedding, FAISS persistence
│   ├── rag.py                     # Retriever + prompt + OpenRouter chain
│   ├── prompts.py                 # Grounded-answer and refusal prompts
│   └── i18n.py                    # UI labels and language metadata
├── templates/
│   ├── corpus.html.j2             # Language-aware report template
│   └── style.css                  # Print styles, including RTL rules
├── scripts/
│   ├── update_corpus.py           # Fetch + render + manifest + index
│   ├── build_index.py             # Rebuild indexes from committed PDFs
│   └── daily_update.ps1           # Update, test, commit, push
├── data/
│   ├── source/                    # Committed EN/FR/AR PDFs
│   ├── faiss_index/               # Generated per-language indexes (gitignored)
│   ├── cache/                     # Raw Open-Meteo responses (gitignored)
│   └── manifest.json              # Committed generation metadata
├── graphify-out/
│   ├── graph.json                 # Committed queryable graph
│   ├── GRAPH_REPORT.md            # Committed human-readable map
│   └── graph.html                 # Optional local visualization (gitignored)
├── tasks/
│   ├── plan.md                    # Technical plan
│   └── todo.md                    # Task status
├── tests/
│   ├── fixtures/
│   │   ├── open_meteo_forecast.json
│   │   └── open_meteo_archive.json
│   ├── test_open_meteo.py
│   ├── test_pdf_generator.py
│   ├── test_ingest.py
│   ├── test_rag.py
│   ├── test_update_corpus.py
│   └── test_app_import.py
├── spec/
│   └── SPEC-weather-rag-chatbot.md
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

## Context Management: Graphify + Project Memory

### Why

The session context window is 200k tokens. Loading the full repository, generated PDFs, and long chat histories will exhaust it. The project must keep a compact, persistent map and a written handoff so a new session can resume with targeted reads instead of a full-context reload.

### Graphify workflow

- Build the initial graph after the first implementation slice exists: `graphify .`.
- Update it after source, test, template, or documentation changes: `graphify . --update`.
- Use `graphify query "<question>"` or `graphify explain "<symbol>"` to locate relevant files before opening them.
- Use the graph as the first navigation step for questions such as “where is the retrieval chain built?” or “which module owns Open-Meteo parsing?”
- Exclude `data/source/`, `data/faiss_index/`, and `data/cache/` from graph extraction. The PDFs are the RAG corpus, not developer context. If Graphify cannot exclude them by configuration, run it against the code/docs subset explicitly.
- Commit `graphify-out/graph.json` and `graphify-out/GRAPH_REPORT.md`.
- Gitignore local Graphify runtime files, interpreter paths, manifests, caches, and `graphify-out/graph.html` unless the team explicitly decides the HTML is small enough to commit.
- Never treat an inferred graph edge as a source fact. Follow the graph to the cited file and read the relevant section before changing behavior.

### Project memory workflow

`PROJECT_MEMORY.md` is the durable session handoff. It must contain:

- Current status: spec approval, plan/task progress, last completed step, next action.
- Approved decisions: stack, languages, data source, locations, schedule, push policy.
- Architecture map: modules and their responsibilities.
- Commands: setup, update, test, run, graphify, push.
- Known risks and open questions.
- A short append-only session log: date, what changed, tests run, next step.

Update `PROJECT_MEMORY.md` at the end of every implementation session and after any decision that changes scope, architecture, or commands. Keep it concise; link to the spec and task files rather than duplicating them.

### Session-start protocol

`AGENTS.md` must instruct every new session to:

1. Read `PROJECT_MEMORY.md`.
2. Read the current `tasks/todo.md`.
3. Read the relevant spec section, not the entire spec if only one area is needed.
4. Query `graphify-out/graph.json` before scanning the repository.
5. Open only the files cited by the graph or memory.
6. At the end, update `PROJECT_MEMORY.md`, mark tasks, and run `graphify . --update` if structure changed.

### Memory boundaries

- `PROJECT_MEMORY.md` is versioned and committed.
- Do not store secrets, API keys, raw API responses, or long chat transcripts in memory.
- Do not let memory drift from the spec; when they conflict, the approved spec wins and memory is corrected.
- If Graphify is unavailable, fall back to targeted `grep`/`glob` and record the limitation in memory.

## Generated Corpus Requirements

Each language gets a separate PDF of at least six pages. All three PDFs are generated from the same language-neutral data model so numbers and timestamps stay consistent.

Content for each PDF:

1. **Cover and generation notice** — title, generation timestamp in `Africa/Tunis`, source attribution to Open-Meteo, and the notice: “Generated weather report — not an official meteorological publication.”
2. **National overview** — Mediterranean north, semi-arid center, arid south; current seasonal context.
3. **Regional profiles** — Tunis, Sousse, Sfax, Tozeur, Tabarka, Djerba, and Jendouba; current conditions and typical ranges.
4. **Current conditions and 7-day forecast** — temperature, apparent temperature, humidity, precipitation, weather code, and wind for each location.
5. **Monthly climate normals** — average high/low temperatures and rainfall computed from the last 10 years of Open-Meteo archive data.
6. **Seasonal travel guidance** — best months by region, heat, rain, wind, and sea-breeze considerations.
7. **Extreme weather and safety** — sirocco, sandstorms, flash floods, coastal wind; general precautions.
8. **Methodology, attribution, and glossary** — data source URL, retrieval date, units, and definitions.

Every page must include a footer with the generation timestamp and source attribution. The English, French, and Arabic PDFs must contain the same underlying figures and dates.

The Arabic PDF must have a correct Unicode text layer. A test must extract Arabic keywords and at least one Arabic sentence from the generated PDF and assert that the text is not reversed or mojibake.

## RAG Behavior

### Ingestion

- Load each language PDF with `PyMuPDFLoader` so page metadata is retained.
- Split with `RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=120)`.
- Store `source`, `page`, `language`, and `chunk_id` in each chunk’s metadata.
- Embed chunks with the configured multilingual Hugging Face model.
- Persist each language index separately:
  - `data/faiss_index/en`
  - `data/faiss_index/fr`
  - `data/faiss_index/ar`
- If an index is missing when the app starts, show a clear instruction to run `python scripts/update_corpus.py` or `python scripts/build_index.py --reuse-pdfs`.

### Retrieval and answering

- Select the index that matches the UI language.
- Retrieve the top 4 chunks by similarity.
- Build a prompt containing only retrieved context, the corpus generation timestamp, and recent conversation history.
- Require the model to:
  - Answer only from the supplied context.
  - Answer in the selected language (English, French, or Arabic).
  - Say it cannot find the answer in the generated corpus when context is insufficient.
  - Cite page numbers in the form `[p. N]`.
  - Include the corpus timestamp when discussing current conditions or forecasts.
  - Avoid presenting the generated report as an official meteorological publication.
- Return both the answer and a de-duplicated list of cited pages/sources.
- Keep the last 6 messages (3 turns) as conversation history.
- Do not add query rewriting, reranking, or a second LLM call in V1.
- If the corpus is older than `MAX_DATA_AGE_HOURS` (default 36), display a stale-data warning in the UI. The chatbot may still answer, but must state the generation date.

### UI

- Streamlit chat interface with `st.chat_message` and `st.chat_input`.
- Language selector for English, French, and Arabic. Changing language changes UI labels, the active index, and the answer language.
- Arabic UI uses right-to-left layout and an appropriate Arabic font.
- Display the assistant answer and an expandable “Sources” section listing cited PDF pages.
- Show a persistent banner: “Generated from Open-Meteo data on <timestamp>. Updated daily; not live weather.”
- Show a stale-data warning when the manifest is older than the configured limit.
- Provide a “Clear chat” button.
- Show a friendly configuration error if `OPENROUTER_API_KEY` is missing.
- Do not expose the API key or raw environment values in the UI.

## Daily Update and Commit

`scripts/daily_update.ps1` must:

1. Activate the project virtual environment.
2. Run `python scripts/update_corpus.py`.
3. Run `pytest -q`.
4. If tests fail, stop without committing.
5. Stage only `data/source/*.pdf`, `data/manifest.json`, and any source files that changed intentionally.
6. Commit with a message such as `chore: refresh Tunisia weather corpus 2026-12-14`.
7. Push to `origin` on the current branch.
8. If no `origin` remote is configured, fail with a clear message before committing.
9. If the push fails, leave the commit intact and exit non-zero so the automation reports a failed run.
10. Exit non-zero on any failure so the automation reports a failed run.

The OpenCode automation must invoke the PowerShell script daily at 06:00 `Africa/Tunis`. It must not silently commit FAISS indexes, caches, `.env`, or secrets. If the machine is off at the scheduled time, the missed run is surfaced in the automation status rather than backfilled automatically.

Git credentials are provided by the local Git configuration or credential manager. They must never be written into the repository, `.env`, or logs.

## Configuration

`.env.example`:

```dotenv
OPENROUTER_API_KEY=
OPENROUTER_MODEL=nvidia/nemotron-3.5-lightning:free
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
OPENROUTER_SITE_URL=http://localhost:8501
OPENROUTER_APP_NAME=Tunisia Weather RAG

EMBEDDING_MODEL=sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
RETRIEVAL_K=4

OPEN_METEO_FORECAST_URL=https://api.open-meteo.com/v1/forecast
OPEN_METEO_ARCHIVE_URL=https://archive-api.open-meteo.com/v1/archive
UPDATE_TIMEZONE=Africa/Tunis
MAX_DATA_AGE_HOURS=36

PDF_DIR=data/source
FAISS_DIR=data/faiss_index
CACHE_DIR=data/cache
MANIFEST_PATH=data/manifest.json

GIT_REMOTE=origin
GRAPHIFY_OUTPUT_DIR=graphify-out
```

`config.py` must load these values, validate required paths, and avoid importing Streamlit. Secrets must never be logged.

## Code Style

- Type hints on public functions.
- Small functions with one responsibility.
- Dataclasses for settings, location records, weather observations, and retrieved sources.
- No global mutable state except cached index/model loaders.
- Prefer explicit imports over wildcard imports.
- Keep prompts in `prompts.py`, not inline in the UI.
- Keep translated UI strings in `i18n.py`, not scattered through `app.py`.

Example:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class RetrievedSource:
    language: str
    page: int
    source: str
    chunk_id: str


def format_sources(sources: list[RetrievedSource]) -> str:
    """Render unique sources as a compact citation list."""
    seen: set[tuple[str, int]] = set()
    lines: list[str] = []
    for item in sources:
        key = (item.source, item.page)
        if key not in seen:
            seen.add(key)
            lines.append(f"- {item.source}, p. {item.page}")
    return "\n".join(lines)
```

## Testing Strategy

Use pytest. Tests must not require an OpenRouter key or network access unless explicitly marked as manual/integration.

- **`test_open_meteo.py`** — parse checked-in forecast/archive fixtures; verify timezone handling, location mapping including Jendouba, and monthly-normal calculations; verify retry/timeout behavior with a mocked transport.
- **`test_pdf_generator.py`** — render all three PDFs from a fixture; assert at least six pages each, source attribution, timestamp footer, Jendouba presence, and matching numeric values across languages; assert Arabic extraction contains expected Arabic words and is not reversed.
- **`test_ingest.py`** — loading each PDF yields chunks with page/language metadata; FAISS save/load round-trip works with a deterministic fake embedding model.
- **`test_rag.py`** — prompt construction includes retrieved context, language instruction, timestamp, and history; source formatting de-duplicates pages; missing-context behavior is represented in the prompt contract. Mock the chat model; no network.
- **`test_update_corpus.py`** — `--dry-run` uses fixtures, writes PDFs/manifest atomically, and does not require network or an OpenRouter key; a failed fetch leaves previous artifacts intact.
- **`test_app_import.py`** — app module imports without requiring a key at import time.
- **Manual check** — with a real key, ask in each language: “What is the best month to visit Tozeur?”, “How much rain does Tabarka get in winter?”, “What is the weather in Jendouba?”, and “What is the weather in Paris?” The last must be refused.

Target: all non-network tests pass with `pytest -q`.

## Boundaries

### Always

- Attribute data to Open-Meteo and show the generation timestamp.
- Keep all three language PDFs numerically consistent.
- Cite PDF pages in answers.
- Keep secrets in `.env`; never commit `.env`.
- Commit the three PDFs and the manifest after a successful daily update.
- Push the daily commit to `origin`.
- Run tests before committing.
- Keep index building independent of the OpenRouter key.
- Use the retrieved context as the only factual basis for answers.
- Verify Arabic PDF text extraction before considering the corpus complete.
- Keep `PROJECT_MEMORY.md` current at the end of each session.
- Update `graphify-out/` after structural code or documentation changes.
- Query the graph before scanning the repository in a new session.

### Ask first

- Adding a new runtime dependency.
- Changing the data source or adding a paid API.
- Changing the daily schedule or timezone.
- Adding or removing locations.
- Changing the embedding model, chat model, or vector store.
- Changing the Git remote URL, branch, or push credentials.
- Changing the Graphify scope or committing `graphify-out/graph.html`.
- Changing the UI framework or adding a second interface.

### Never

- Invent weather figures or present generated content as official observations.
- Add live weather lookups inside the chat turn; the corpus refreshes daily, not per message.
- Log or display the OpenRouter key or Git credentials.
- Commit FAISS indexes, API caches, `.env`, or secrets.
- Silently fall back to the model’s general knowledge when retrieval is empty.
- Scrape sources that prohibit automated access.
- Commit a failed or partial corpus update.
- Store raw chat transcripts or secrets in `PROJECT_MEMORY.md`.
- Treat inferred Graphify edges as verified code facts without checking the source.

## Success Criteria

- [ ] `python scripts/update_corpus.py` fetches Open-Meteo data, generates three PDFs and a manifest, and builds three FAISS indexes from a clean checkout.
- [ ] Each PDF has at least six pages and includes the generation timestamp and Open-Meteo attribution.
- [ ] English, French, and Arabic PDFs contain the same underlying figures and dates.
- [ ] Jendouba appears in all three PDFs and in the RAG corpus.
- [ ] Arabic text extraction from the generated PDF passes the reversal/mojibake test.
- [ ] The three PDFs and `data/manifest.json` are committed; indexes, caches, and secrets are not.
- [ ] `streamlit run app.py` opens a working chat UI with EN/FR/AR selection and RTL Arabic.
- [ ] A question answerable from the corpus returns a grounded answer with page citations in the selected language.
- [ ] A question outside the corpus returns an explicit “not in the generated corpus” response.
- [ ] Current-condition answers include the corpus timestamp.
- [ ] Conversation history is preserved within a session and can be cleared.
- [ ] Missing API key produces a clear, non-crashing configuration message.
- [ ] A stale corpus produces a visible warning.
- [ ] `pytest -q` passes without network access or an API key.
- [ ] The OpenCode automation is scheduled for 06:00 `Africa/Tunis` and runs the update/test/commit/push script.
- [ ] The daily job pushes successfully to `origin`; a missing remote or failed push is reported as a failure.
- [ ] `graphify-out/graph.json` and `GRAPH_REPORT.md` are committed and queryable.
- [ ] `PROJECT_MEMORY.md` contains the current status and next action.
- [ ] A fresh session can read `PROJECT_MEMORY.md`, query the graph, and continue without loading the whole repository.
- [ ] No secret is present in source, logs, memory, or committed files.

## Out of Scope (Deferred)

- Real-time weather alerts or per-message live API calls — V1 refreshes the corpus daily.
- User-uploaded PDFs or custom corpora.
- User accounts, authentication, and persisted chat history across sessions.
- Production deployment, containers, and hosted vector databases.
- Voice input/output.
- More languages beyond English, French, and Arabic.
- Query rewriting, reranking, hybrid search, and evaluation dashboards.
- A CLI chat interface — Streamlit only for V1.
- Historical weather charts and visualizations.
- An external memory service or vector database for developer context.
- Automatic remote push from a machine without configured Git credentials.
- Committing `graphify-out/graph.html` unless it proves small and useful.

## Resolved Decisions (2026-12-14)

1. Git remote: `origin` = `https://github.com/azizwhibi/TunWeatherAi.git`; default branch `main`; daily job pushes to `origin/main`.
2. Daily automation time: 06:00 `Africa/Tunis`.
3. Graphify outputs, including `graphify-out/graph.html`, are committed.
4. The daily job commits and pushes when generated corpus files change; if there is nothing to commit, it exits successfully without an empty commit.
5. Default OpenRouter model: `nvidia/nemotron-3.5-lightning:free`.
6. Locations: Tunis, Sousse, Sfax, Tozeur, Tabarka, Djerba, and Jendouba.
