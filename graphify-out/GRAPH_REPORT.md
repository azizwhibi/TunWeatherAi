# Graph Report - langchain  (2026-12-14)

## Corpus Check
- cluster-only mode — file stats not available

## Summary
- 278 nodes · 640 edges · 13 communities (10 shown, 3 thin omitted)
- Extraction: 92% EXTRACTED · 8% INFERRED · 0% AMBIGUOUS · INFERRED: 50 edges (avg confidence: 0.92)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `791f7a4f`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Community 0
- Community 1
- Community 2
- Community 3
- Community 4
- Community 5
- Community 6
- Community 7
- Community 8
- Community 9

## God Nodes (most connected - your core abstractions)
1. `load_settings()` - 23 edges
2. `run_update()` - 19 edges
3. `Settings` - 16 edges
4. `fetch_raw_responses()` - 16 edges
5. `raw_to_dataset()` - 16 edges
6. `RAGService` - 13 edges
7. `OpenMeteoError` - 12 edges
8. `WeatherDataset` - 11 edges
9. `main()` - 11 edges
10. `IngestError` - 10 edges

## Surprising Connections (you probably didn't know these)
- `main()` --uses--> `OpenMeteoError`  [INFERRED]
  scripts/update_corpus.py → src/weather_rag/open_meteo.py
- `main()` --uses--> `IngestError`  [INFERRED]
  scripts/build_index.py → src/weather_rag/ingest.py
- `main()` --uses--> `IngestError`  [INFERRED]
  scripts/update_corpus.py → src/weather_rag/ingest.py
- `main()` --uses--> `MissingIndexError`  [INFERRED]
  app.py → src/weather_rag/ingest.py
- `main()` --uses--> `ConfigurationError`  [INFERRED]
  scripts/build_index.py → src/weather_rag/config.py

## Import Cycles
- None detected.

## Communities (13 total, 3 thin omitted)

### Community 0 - "Community 0"
Cohesion: 0.09
Nodes (24): CurrentConditions, ForecastDay, Location, LocationWeather, compute_monthly_normals(), fetch_archive_params(), fetch_dataset(), fetch_forecast_params() (+16 more)

### Community 1 - "Community 1"
Cohesion: 0.09
Nodes (19): build_system_prompt(), build_user_prompt(), format_context(), build_messages(), format_sources(), is_rate_limit_error(), RetrievedSource, sources_from_documents() (+11 more)

### Community 2 - "Community 2"
Cohesion: 0.11
Nodes (12): build_faiss_index(), build_indexes(), get_embeddings(), IngestError, load_chunks(), load_vectorstore(), MissingIndexError, FakeEmbeddings (+4 more)

### Community 3 - "Community 3"
Cohesion: 0.14
Nodes (18): annual_summary(), AnnualSummary, best_months(), format_number(), _mean(), MonthlyNormal, WeatherDataset, month_name() (+10 more)

### Community 4 - "Community 4"
Cohesion: 0.13
Nodes (18): get_service(), _inject_direction(), main(), _render_sources(), _build_env(), ConfigurationError, _int_value(), is_manifest_stale() (+10 more)

### Community 5 - "Community 5"
Cohesion: 0.15
Nodes (10): _commit_artifacts(), main(), parse_args(), run_update(), _sha256(), _write_cache_safely(), _write_json(), PDFRenderError (+2 more)

### Community 6 - "Community 6"
Cohesion: 0.09
Nodes (21): archive_source, dry_run, forecast_source, generated_at, generated_at_local, index_chunks, ar, en (+13 more)

### Community 7 - "Community 7"
Cohesion: 0.19
Nodes (7): main(), parse_args(), fixture_dataset(), fixture_raw(), fixture_settings(), project_root(), temp_settings()

### Community 8 - "Community 8"
Cohesion: 0.23
Nodes (7): _normalized(), _pdf_text(), test_render_all_pdfs(), test_render_single_pdf(), _read_manifest(), test_dry_run_writes_pdfs_and_manifest(), test_fake_index_builder_swaps_indexes()

### Community 9 - "Community 9"
Cohesion: 0.24
Nodes (3): _content_to_text(), RAGAnswer, RAGService

## Knowledge Gaps
- **3 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `load_settings()` connect `Community 4` to `Community 0`, `Community 1`, `Community 2`, `Community 5`, `Community 7`, `Community 9`?**
  _High betweenness centrality (0.079) - this node is a cross-community bridge._
- **Are the 5 inferred relationships involving `run_update()` (e.g. with `Settings` and `PDFRenderError`) actually correct?**
  _`run_update()` has 5 INFERRED edges - model-reasoned connections that need verification._
- **Should `Community 0` be split into smaller, more focused modules?**
  _Cohesion score 0.09435707678075855 - nodes in this community are weakly interconnected._
- **Why does `Settings` connect `Community 4` to `Community 0`, `Community 1`, `Community 2`, `Community 5`, `Community 9`?**
  _High betweenness centrality (0.067) - this node is a cross-community bridge._
- **Are the 8 inferred relationships involving `Settings` (e.g. with `run_update()` and `_write_cache_safely()`) actually correct?**
  _`Settings` has 8 INFERRED edges - model-reasoned connections that need verification._
- **Should `Community 1` be split into smaller, more focused modules?**
  _Cohesion score 0.09176788124156546 - nodes in this community are weakly interconnected._
- **Why does `run_update()` connect `Community 5` to `Community 0`, `Community 8`, `Community 4`?**
  _High betweenness centrality (0.044) - this node is a cross-community bridge._