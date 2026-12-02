# 10k-rag

Question answering over SEC filings (10-K / 10-Q PDFs). PDFs are parsed, chunked, embedded with OpenAI into a local Chroma store, and answered by a LangGraph `retrieve → generate` pipeline. It includes a FastAPI backend (`api/`) and a Next.js chat UI (`web/`).

## Prerequisites

- Python 3.11 + [uv](https://docs.astral.sh/uv/)
- Node.js 20.9+ and npm
- A `.env` file in the repo root with at least `OPENAI_API_KEY` (and the `LANGSMITH_*` / `LANGCHAIN_*` variables if you want tracing)

## Backend

```powershell
uv sync
uv run uvicorn api.main:app --reload --port 8000
```

Interactive docs: http://localhost:8000/docs

| Method | Path         | Body                                                        | Returns |
|--------|--------------|-------------------------------------------------------------|---------|
| GET    | `/health`    | –                                                           | `{status}` |
| GET    | `/companies` | –                                                           | `["Google", "Meta", ...]` (from Chroma metadata) |
| POST   | `/query`     | JSON `{question, company?}`                                 | `{answer, sources: [{company, filing, period, snippet}]}` |
| POST   | `/ingest`    | multipart: `file` (PDF), `company`, `filing`, `period`      | `{source, company, filing, period, chunks}` (201) |

If you leave out `company` (or send it empty), every company is searched. Uploading a file with the same name again replaces its chunks instead of duplicating them.

Optional settings (env vars or `.env`, read by `src/config.py`): `CHAT_MODEL` (default `gpt-4o-mini`), `EMBEDDING_MODEL` (`text-embedding-3-small`), `CHROMA_DIR` (`./chroma_db`), `RETRIEVAL_K` (5), `CHUNK_SIZE` (1200), `CHUNK_OVERLAP` (150), `MAX_UPLOAD_MB` (50), `CORS_ORIGINS` (JSON list, default `["http://localhost:3000"]`).

Example upload:

```powershell
curl.exe -F "file=@data/META-10-Q-Q3-2026.pdf" -F company=Meta -F filing=10-Q -F period=Q3-2026 http://localhost:8000/ingest
```

### Tests

The tests use an in-memory Chroma with fake embeddings and a stub LLM, so they need no API key and make no network calls.

```powershell
uv run pytest
```

```powershell
uv run pytest test/test_api.py::test_query_company_filter
```

## Frontend

```powershell
cd web
copy .env.example .env.local   # sets NEXT_PUBLIC_API_URL=http://localhost:8000
npm install
npm run dev
```

Open http://localhost:3000. Pick a company (or "All companies"), ask a question, and expand the sources under each answer. Keep the backend running at the same time.

`npm run build` / `npm run lint` build and lint the app. `NEXT_PUBLIC_API_URL` is baked in at build time, so rebuild after you change it.

## Scripts

- `uv run python check_run.py`: bulk-ingest the PDFs in `data/` into `./chroma_db`
- `uv run python check.py`: run one query from the command line
- `uv run python eval_data.py`: run a LangSmith evaluation on the `10k-qa` dataset
