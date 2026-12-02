from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def test_library_levels_cover_all_four_academic_stages():
    resp = client.get("/api/library/levels")
    assert resp.status_code == 200
    levels = resp.json()
    assert len(levels) == 4
    assert [lvl["level"] for lvl in levels] == [1, 2, 3, 4]
    for lvl in levels:
        assert lvl["document_count"] >= 8
        assert lvl["total_pages"] > 200
        assert len(lvl["areas"]) >= 1


def test_library_documents_catalog_and_filters():
    resp = client.get("/api/library/documents")
    assert resp.status_code == 200
    data = resp.json()
    assert data["country"] == "Ecuador"
    assert data["total_documents"] >= 50
    assert data["total_pages"] >= 4000
    assert all(d["available_on_disk"] is True for d in data["documents"])

    # Filtro por nivel 1 (1.º - 3.º Semestre)
    r_lvl1 = client.get("/api/library/documents", params={"level": 1})
    assert r_lvl1.status_code == 200
    d1 = r_lvl1.json()
    assert d1["total_documents"] >= 8
    assert all(doc["level"] == 1 for doc in d1["documents"])

    # Filtro por CIE-10 y texto
    r_q = client.get("/api/library/documents", params={"q": "O14"})
    assert r_q.status_code == 200
    dq = r_q.json()
    assert any(doc["id"] == "doc_gpc_trastornos_hipertensivos_embarazo" for doc in dq["documents"])


def test_library_document_detail_and_static_pdf_serving():
    resp = client.get("/api/library/documents/doc_gpc_trastornos_hipertensivos_embarazo")
    assert resp.status_code == 200
    doc = resp.json()
    assert doc["level"] == 4
    assert doc["available_on_disk"] is True
    assert any(c["id"] == "case_preeclampsia_01" for c in doc["related_cases"])

    # Verificar que el PDF real se sirve correctamente por /static/pdfs/...
    pdf_resp = client.get(doc["pdf_url"])
    assert pdf_resp.status_code == 200
    assert "pdf" in pdf_resp.headers.get("content-type", "").lower()
    assert pdf_resp.content[:4] == b"%PDF"

    # 404 para documento inexistente
    r_404 = client.get("/api/library/documents/doc_inexistente_xyz")
    assert r_404.status_code == 404


def test_library_semantic_search_returns_grounded_hits_with_page():
    resp = client.get(
        "/api/library/search",
        params={"q": "sulfato de magnesio preeclampsia criterios de severidad", "top_k": 5},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_hits"] >= 1
    first = data["hits"][0]
    assert first["page"] >= 1
    assert len(first["snippet"]) > 30
    if first["pdf_page_url"]:
        assert "#page=" in first["pdf_page_url"]


def test_library_search_covers_level_1_basic_cycle_documents():
    resp = client.get(
        "/api/library/search",
        params={"q": "consentimiento informado paciente autonomia", "level": 1, "top_k": 5},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_hits"] >= 1
    assert any(h["document_id"] == "doc_consentimiento_informado_msp" for h in data["hits"])
    assert all(h["level"] == 1 for h in data["hits"])

