import uuid
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient  # httpx-based client
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.embeddings import DeterministicFakeEmbedding

from api.main import create_app


class RecordingLLM:
    """Stand-in chat model: records prompts and returns a canned answer (no network)."""

    def __init__(self, answer: str = "Total liabilities were $X (Item 1)."):
        self.answer = answer
        self.prompts: list[str] = []
        self.fail = False

    def invoke(self, prompt):
        if self.fail:
            raise RuntimeError("upstream down")
        self.prompts.append(prompt)
        return SimpleNamespace(content=self.answer)


SEED = [
    ("Meta total liabilities increased to 120 billion.", {"Company": "Meta", "filing": "10-Q", "Period": "Q3-2026", "source": "meta.pdf"}),
    ("Meta revenue grew due to advertising.", {"Company": "Meta", "filing": "10-Q", "Period": "Q3-2026", "source": "meta.pdf"}),
    ("Google total liabilities were 130 billion.", {"Company": "Google", "filing": "10-Q", "Period": "Q3-2026", "source": "goog.pdf"}),
]


@pytest.fixture
def vectorstore():
    # In-memory Chroma with deterministic fake embeddings: real filtering, no OpenAI calls.
    vs = Chroma(collection_name=f"test-{uuid.uuid4().hex}", embedding_function=DeterministicFakeEmbedding(size=64))
    vs.add_documents([Document(page_content=t, metadata=m) for t, m in SEED])
    yield vs
    vs.delete_collection()


@pytest.fixture
def llm():
    return RecordingLLM()


@pytest.fixture
def client(vectorstore, llm):
    with TestClient(create_app(vectorstore=vectorstore, llm=llm)) as c:
        yield c


def make_pdf(text: str) -> bytes:
    """Build a minimal single-page PDF containing `text` (with a correct xref table)."""
    stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, obj in enumerate(objects, start=1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % i + obj + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    for off in offsets:
        out += b"%010d 00000 n \n" % off
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, xref)
    return bytes(out)
