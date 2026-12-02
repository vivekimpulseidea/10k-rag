# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

A retrieval-augmented QA pipeline over SEC filings (PDFs in `data/`): PDFs are parsed, chunked, embedded into a local Chroma store, and queried through a LangGraph `retrieve → generate` graph using OpenAI models. Runs are traced to LangSmith. `api/` is a FastAPI service that wraps it, and `web/` is a Next.js chat UI that calls the API.

## Commands

Python 3.11 is managed with `uv`. Run everything from the repo root, because imports use `src.*` / `api.*` and paths like `./chroma_db` are relative.

```powershell
uv sync
uv run uvicorn api.main:app --reload --port 8000   # backend
uv run pytest                                      # API tests (offline: fake embeddings + stub LLM)
uv run pytest test/test_api.py::test_query_company_filter
uv run python check_run.py    # bulk ingest data/*.pdf into ./chroma_db
uv run python check.py        # one CLI query
uv run python eval_data.py    # LangSmith eval on dataset "10k-qa"
```

```powershell
cd web; npm run dev     # http://localhost:3000, needs NEXT_PUBLIC_API_URL (see web/.env.example)
cd web; npm run lint; npm run build
```

`.claude/launch.json` defines `api` (port 8000) and `web` (port 3000) preview servers.

`.env` (gitignored, do not modify) provides `OPENAI_API_KEY` and the LangSmith/LangChain tracing vars. `main.py` is the uv placeholder and is not used.

## Architecture

- `src/config.py`: `get_settings()` returns a cached pydantic-settings `Settings` (`.env`, `extra="ignore"`) with the model names, `chroma_dir`, `retrieval_k`, chunk params, upload limit and CORS origins. Read config from here rather than hard-coding it.
- `src/parser.py`: `extract_text(pdf)` uses pdfplumber and is `@traceable`.
- `src/splitter.py`: `chunk(...)` uses a `RecursiveCharacterTextSplitter` whose first separator is `"\n\nItem "`, so splits prefer SEC Item boundaries.
- `src/ingest.py`: `load_vectorstore()`, `build_index()`, `replace_source()` (deletes a source's chunks, then adds them with deterministic ids `"{source}::{i}"`) and `list_companies()`.
- `src/graph.py`: `build_graph(vectorstore, llm=None)`. `State` has an optional `company`. `retrieve(state, vectorstore, company=None, k=None)` filters on `{"Company": company}` only when one is given; otherwise it searches every company. `generate` skips the LLM when nothing was retrieved. The LLM can be injected (tests pass a stub).
- `api/main.py`: `create_app(vectorstore=None, llm=None)` factory. The lifespan loads Chroma and compiles the graph once, onto `app.state`. Handlers are sync `def` so the blocking LLM and Chroma calls run in the threadpool. Upstream failures return 502 with no internal details. `/ingest` checks the extension and `%PDF` magic bytes and stores `source` as `upload/<filename>`.
- `test/`: `conftest.py` builds a per-test in-memory Chroma (`DeterministicFakeEmbedding`) seeded with Meta and Google chunks, plus a `RecordingLLM`. `make_pdf()` generates a real minimal PDF for the ingest tests.
- `web/src/lib/api.ts`: typed fetch client that turns FastAPI `detail` errors into messages. `web/src/components/Chat.tsx` is the client-side chat UI. `web/` uses Next.js 16 and Tailwind v4; read `web/AGENTS.md` and `web/node_modules/next/dist/docs/` before using Next APIs.

Chunk metadata keys are `Company`, `filing`, `Period`, `source` (note the capitalization). Filters, `/companies`, the prompt and the API's `sources` mapping all depend on them.

## Gotchas

- Re-running `check_run.py` appends to the collection without deduplicating, so delete `chroma_db/` before bulk re-ingesting. `/ingest` replaces chunks by source and does not have this problem.
- Query-time and ingest-time embedding models must match (`EMBEDDING_MODEL`).
- `check_run.py` labels the 10-Q PDFs as `"filing": "10-K"`.
- `eval_data.py` adds a duplicate dataset example on every run, and its reference answer is a placeholder.
- `NEXT_PUBLIC_API_URL` is inlined at build time, and the backend's `CORS_ORIGINS` must include the frontend's origin.
