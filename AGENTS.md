# Agent Instructions

This project uses Graphify and a versioned memory file to keep sessions within the 200k-token context window. Follow this protocol before reading code.

## Session start

1. Read `PROJECT_MEMORY.md`.
2. Read the current `tasks/todo.md`.
3. Read only the relevant section of `spec/SPEC-weather-rag-chatbot.md`.
4. If `graphify-out/graph.json` exists, use it before scanning the repository:
   ```powershell
   graphify query "How does the retrieval pipeline work?"
   graphify explain "RAGService"
   ```
5. Open only files cited by the graph, memory, or task.
6. Do not load generated PDFs, FAISS indexes, or caches as development context.

## Work rules

- Keep `PROJECT_MEMORY.md` current at the end of every session.
- Update `tasks/todo.md` as tasks complete.
- Run `graphify . --update` after source, test, template, or documentation changes.
- Run `pytest -q` before committing.
- Never commit `.env`, `data/faiss_index/`, `data/cache/`, or secrets.
- Commit the generated PDFs, `data/manifest.json`, and Graphify outputs.
- When memory and the approved spec conflict, the spec wins; correct memory.
- Do not store raw chat transcripts or credentials in memory.
- Treat inferred Graphify edges as leads, not verified facts; read the cited source.

## Session end

Update `PROJECT_MEMORY.md` with:

- What changed
- Tests run and their result
- Current blockers
- The next concrete action
- Any commands a fresh session needs

Then run:

```powershell
graphify . --update
pytest -q
git status
```

## Commands

```powershell
python scripts/update_corpus.py
python scripts/build_index.py --reuse-pdfs
streamlit run app.py
pytest -q
ruff check .
graphify query "<question>"
```
