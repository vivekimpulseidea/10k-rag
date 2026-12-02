"""FastAPI service exposing the 10-K/10-Q RAG pipeline.

Run with:  uv run uvicorn api.main:app --reload --port 8000
"""

import logging
import os
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from langchain_chroma import Chroma
from langchain_core.language_models import BaseChatModel
from pydantic import BaseModel, Field

from src.config import get_settings
from src.graph import build_graph
from src.ingest import list_companies, load_vectorstore, replace_source
from src.parser import extract_text
from src.splitter import chunk

log = logging.getLogger("api")


class QueryRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    company: str | None = None


class Source(BaseModel):
    company: str | None
    filing: str | None
    period: str | None
    snippet: str


class QueryResponse(BaseModel):
    answer: str
    sources: list[Source]


class IngestResponse(BaseModel):
    source: str
    company: str
    filing: str
    period: str
    chunks: int


def create_app(vectorstore: Chroma | None = None, llm: BaseChatModel | None = None) -> FastAPI:
    """Build the app. Tests inject a vectorstore/LLM; otherwise they are created once at startup."""
    settings = get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.vectorstore = vectorstore or load_vectorstore()
        app.state.graph = build_graph(app.state.vectorstore, llm)
        yield

    app = FastAPI(title="10k-rag API", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.get("/companies")
    def companies() -> list[str]:
        return list_companies(app.state.vectorstore)

    # Sync handlers run in FastAPI's threadpool, so blocking LLM/Chroma calls don't stall the event loop.
    @app.post("/query")
    def query(req: QueryRequest) -> QueryResponse:
        company = (req.company or "").strip() or None
        try:
            result = app.state.graph.invoke(
                {"question": req.question.strip(), "documents": [], "answer": "", "company": company},
                config={"tags": ["10k", "api"], "metadata": {"Company": company}, "run_name": "rag-query"},
            )
        except Exception:
            log.exception("query failed")
            raise HTTPException(status_code=502, detail="The model or vector store failed to answer.")
        sources = [
            Source(
                company=d.metadata.get("Company"),
                filing=d.metadata.get("filing"),
                period=d.metadata.get("Period"),
                snippet=d.page_content,
            )
            for d in result["documents"]
        ]
        return QueryResponse(answer=result["answer"], sources=sources)

    @app.post("/ingest", status_code=201)
    def ingest(
        file: UploadFile = File(...),
        company: str = Form(..., min_length=1),
        filing: str = Form(..., min_length=1),
        period: str = Form(..., min_length=1),
    ) -> IngestResponse:
        name = Path(file.filename or "").name
        if not name.lower().endswith(".pdf"):
            raise HTTPException(status_code=415, detail="Only PDF files are accepted.")
        data = file.file.read(settings.max_upload_mb * 1024 * 1024 + 1)
        if len(data) > settings.max_upload_mb * 1024 * 1024:
            raise HTTPException(status_code=413, detail=f"File exceeds {settings.max_upload_mb} MB.")
        if not data.startswith(b"%PDF"):
            raise HTTPException(status_code=415, detail="File is not a valid PDF.")

        fd, tmp_path = tempfile.mkstemp(suffix=".pdf")
        try:
            with os.fdopen(fd, "wb") as tmp:
                tmp.write(data)
            try:
                text = extract_text(tmp_path)
            except Exception:
                log.exception("pdf parse failed")
                raise HTTPException(status_code=422, detail="Could not read the PDF.")
        finally:
            os.unlink(tmp_path)
        if not text.strip():
            raise HTTPException(status_code=422, detail="No extractable text found in the PDF.")

        meta = {"Company": company.strip(), "filing": filing.strip(), "Period": period.strip(), "source": f"upload/{name}"}
        docs = chunk(text, settings.chunk_size, settings.chunk_overlap, meta)
        try:
            n = replace_source(app.state.vectorstore, docs, meta["source"])
        except Exception:
            log.exception("indexing failed")
            raise HTTPException(status_code=502, detail="Embedding or indexing failed.")
        return IngestResponse(source=meta["source"], company=meta["Company"], filing=meta["filing"], period=meta["Period"], chunks=n)

    return app


app = create_app()
