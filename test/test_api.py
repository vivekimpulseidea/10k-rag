from conftest import make_pdf


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_companies_lists_distinct_sorted(client):
    r = client.get("/companies")
    assert r.status_code == 200
    assert r.json() == ["Google", "Meta"]


def test_query_returns_answer_and_sources(client, llm):
    r = client.post("/query", json={"question": "What are total liabilities?"})
    assert r.status_code == 200
    body = r.json()
    assert body["answer"] == llm.answer
    assert body["sources"], "expected retrieved sources"
    src = body["sources"][0]
    assert set(src) == {"company", "filing", "period", "snippet"}
    assert {s["company"] for s in body["sources"]} == {"Meta", "Google"}  # no filter -> all companies


def test_query_company_filter(client, llm):
    r = client.post("/query", json={"question": "total liabilities", "company": "Google"})
    assert r.status_code == 200
    sources = r.json()["sources"]
    assert sources and all(s["company"] == "Google" for s in sources)
    assert "Meta" not in llm.prompts[-1]


def test_query_unknown_company_skips_llm(client, llm):
    r = client.post("/query", json={"question": "anything", "company": "Nobody"})
    assert r.status_code == 200
    assert r.json()["sources"] == []
    assert llm.prompts == []


def test_query_blank_company_means_all(client):
    r = client.post("/query", json={"question": "liabilities", "company": "  "})
    assert {s["company"] for s in r.json()["sources"]} == {"Meta", "Google"}


def test_query_validation(client):
    assert client.post("/query", json={"question": ""}).status_code == 422
    assert client.post("/query", json={}).status_code == 422


def test_query_upstream_failure_returns_502(client, llm):
    llm.fail = True
    r = client.post("/query", json={"question": "liabilities"})
    assert r.status_code == 502
    assert "upstream down" not in r.text  # internal error details are not leaked


def _form(**overrides):
    data = {"company": "Acme", "filing": "10-K", "period": "FY-2026"}
    data.update(overrides)
    return data


def test_ingest_pdf_indexes_and_lists_company(client):
    pdf = make_pdf("Item 7 Acme total liabilities were 5 million")
    r = client.post("/ingest", files={"file": ("acme.pdf", pdf, "application/pdf")}, data=_form())
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["company"] == "Acme" and body["chunks"] >= 1
    assert "Acme" in client.get("/companies").json()

    q = client.post("/query", json={"question": "liabilities", "company": "Acme"}).json()
    assert q["sources"][0]["period"] == "FY-2026"
    assert "Acme total liabilities" in q["sources"][0]["snippet"]


def test_ingest_same_file_replaces_not_duplicates(client, vectorstore):
    pdf = make_pdf("Acme liabilities")
    for _ in range(2):
        assert client.post("/ingest", files={"file": ("acme.pdf", pdf, "application/pdf")}, data=_form()).status_code == 201
    got = vectorstore.get(where={"source": "upload/acme.pdf"})
    assert len(got["ids"]) == 1


def test_ingest_rejects_non_pdf(client):
    r = client.post("/ingest", files={"file": ("notes.txt", b"hello", "text/plain")}, data=_form())
    assert r.status_code == 415
    r = client.post("/ingest", files={"file": ("fake.pdf", b"not a pdf", "application/pdf")}, data=_form())
    assert r.status_code == 415


def test_ingest_requires_metadata(client):
    pdf = make_pdf("x")
    r = client.post("/ingest", files={"file": ("a.pdf", pdf, "application/pdf")}, data={"company": "Acme"})
    assert r.status_code == 422


def test_cors_allows_frontend_origin(client):
    r = client.options(
        "/query",
        headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "POST"},
    )
    assert r.headers.get("access-control-allow-origin") == "http://localhost:3000"
    r = client.options(
        "/query",
        headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "POST"},
    )
    assert "access-control-allow-origin" not in r.headers
