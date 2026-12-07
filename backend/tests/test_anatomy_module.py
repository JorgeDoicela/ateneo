import sys
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from main import app  # noqa: E402
from modules.anatomy.service import AnatomyTutorService  # noqa: E402

client = TestClient(app)


def test_list_available_organs():
    resp = client.get("/api/anatomy/organs")
    assert resp.status_code == 200
    organs = resp.json()
    ids = {o["id"] for o in organs}
    assert "heart" in ids
    assert "lungs" in ids


def test_get_heart_and_lungs_organ_descriptors():
    heart_resp = client.get("/api/anatomy/organs/heart")
    assert heart_resp.status_code == 200
    heart_data = heart_resp.json()
    assert heart_data["model_url"] == "/models/anatomy_heart.glb"
    assert "Heart_Coronary_LAD" in {s["id"] for s in heart_data["structures"]}

    lungs_resp = client.get("/api/anatomy/organs/lungs")
    assert lungs_resp.status_code == 200
    lungs_data = lungs_resp.json()
    assert lungs_data["model_url"] == "/models/anatomy_lungs.glb"
    lung_ids = {s["id"] for s in lungs_data["structures"]}
    assert {"Lung_RUL", "Lung_RML", "Lung_RLL", "Lung_LUL", "Lung_LLL", "Lung_Carina", "Lung_Diaphragm"}.issubset(lung_ids)


def test_get_unknown_organ_returns_404():
    resp = client.get("/api/anatomy/organs/unknown_organ")
    assert resp.status_code == 404


def test_extract_spatial_directives_for_lungs():
    svc = AnatomyTutorService()
    raw = (
        "El lóbulo superior derecho es el sitio predilecto de reactivación tuberculosa.\n"
        '[[DIRECTIVES:[{"action":"focus_structure","target":"Lung_RUL"},{"action":"set_explode","value":0.8},{"action":"set_rr","value":24}]]]'
    )
    clean, directives = svc._extract_directives(raw, organ_id="lungs")
    assert "[[DIRECTIVES" not in clean
    assert len(directives) == 3
    assert directives[0]["target"] == "Lung_RUL"
    assert directives[1]["action"] == "set_explode"
    assert directives[2]["action"] == "set_rr"


def test_stream_anatomy_tutor_socratic_lungs():
    def fake_stream(*args, **kwargs):
        yield "¿Por qué la presión parcial de O2 favorece al lóbulo superior derecho en TB? "
        yield '[[DIRECTIVES:[{"action":"focus_structure","target":"Lung_RUL"}]]]'

    with patch("modules.anatomy.service.llm_gateway.generate_stream", side_effect=fake_stream):
        resp = client.post(
            "/api/anatomy/tutor/stream",
            json={
                "organ_id": "lungs",
                "question": "Explica la TB apical",
                "selected_structure_id": "Lung_RUL",
                "pathology_mode": "tb_apical",
                "respiratory_rate": 22,
                "socratic_mode": True,
                "explode_amount": 0.5,
                "cutaway_active": False,
                "history": [],
            },
        )
    assert resp.status_code == 200
    body = resp.text
    assert '"event": "start"' in body
    assert '"event": "directives"' in body
    assert '"Lung_RUL"' in body
    assert '"done": true' in body


def test_lungs_quiz_and_telemetry_pipeline():
    gen_resp = client.post("/api/anatomy/quiz/generate", json={"organ_id": "lungs", "exclude_ids": []})
    assert gen_resp.status_code == 200
    assert gen_resp.json()["organ_id"] == "lungs"

    eval_resp = client.post(
        "/api/anatomy/quiz/evaluate",
        json={
            "organ_id": "lungs",
            "question_id": "lungs_q_01",
            "selected_structure_id": "Lung_RUL",
            "student_explanation": "",
        },
    )
    assert eval_resp.status_code == 200
    assert eval_resp.json()["is_structure_correct"] is True

    tel_resp = client.post(
        "/api/anatomy/telemetry",
        json={
            "events": [
                {
                    "session_id": "test_session_01",
                    "organ_id": "lungs",
                    "event_type": "structure_dwell",
                    "structure_id": "Lung_RUL",
                    "explode_amount": 0.85,
                    "cutaway_active": False,
                    "isolate_active": True,
                    "pathology_mode": "tb_apical",
                    "socratic_mode": True,
                    "dwell_ms": 4200,
                }
            ]
        },
    )
    assert tel_resp.status_code == 200
    assert tel_resp.json()["accepted"] == 1

    # Sin autenticación debe rechazar acceso a telemetría agregada/CSV
    unauth_sum = client.get("/api/anatomy/telemetry/summary?organ_id=lungs")
    assert unauth_sum.status_code in (401, 403)

    from auth.security import create_access_token, DEMO_USERS_DB
    docente_token = create_access_token(DEMO_USERS_DB["docente@ateneo.edu.ec"])
    headers = {"Authorization": f"Bearer {docente_token}"}

    sum_resp = client.get("/api/anatomy/telemetry/summary?organ_id=lungs", headers=headers)
    assert sum_resp.status_code == 200
    assert sum_resp.json()["total_events"] >= 1

    csv_resp = client.get("/api/anatomy/telemetry/export.csv?organ_id=lungs", headers=headers)
    assert csv_resp.status_code == 200
    assert "session_id,user_id,organ_id" in csv_resp.text


def test_quiz_scoring_no_free_points_and_no_length_patch():
    from core.llm_gateway import LLMException

    # Selección incorrecta sin justificación debe recibir 0.0 (cero puntos regalados)
    wrong_resp = client.post(
        "/api/anatomy/quiz/evaluate",
        json={
            "organ_id": "heart",
            "question_id": "heart_q_08",
            "selected_structure_id": "Heart_LV",
            "student_explanation": "",
        },
    )
    assert wrong_resp.status_code == 200
    wrong_data = wrong_resp.json()
    assert wrong_data["is_structure_correct"] is False
    assert wrong_data["spatial_score"] == 0.0
    assert wrong_data["reasoning_score"] is None
    assert wrong_data["reasoning_evaluated"] is False
    assert wrong_data["score"] == 0.0
    assert wrong_data["evaluation_mode"] == "spatial_only"

    # Si falla el LLM, no debe regalar puntos por longitud de texto
    with patch("modules.anatomy.service.llm_gateway.generate", side_effect=LLMException("quota")):
        fallback_resp = client.post(
            "/api/anatomy/quiz/evaluate",
            json={
                "organ_id": "heart",
                "question_id": "heart_q_08",
                "selected_structure_id": "Heart_Valve_Mitral",
                "student_explanation": "Texto largo de prueba que antes disparaba len >= 25 de forma arbitraria.",
            },
        )
    assert fallback_resp.status_code == 200
    fb_data = fallback_resp.json()
    assert fb_data["is_structure_correct"] is True
    assert fb_data["spatial_score"] == 6.0
    assert fb_data["reasoning_evaluated"] is False
    assert fb_data["reasoning_score"] is None
    assert fb_data["score"] == 6.0
    assert fb_data["evaluation_mode"] == "spatial_only_llm_unavailable"


def test_ai_generated_quiz_persistence_and_rubric_evaluation():
    from core.llm_gateway import LLMGenerationResult

    fake_gen = LLMGenerationResult(
        text=(
            '{"clinical_vignette": "Paciente hipertenso de 68 años con disnea paroxística nocturna.", '
            '"prompt": "Identifica la cavidad con sobrecarga crónica de poscarga.", '
            '"hint": "Conformadora del ápex cardíaco.", '
            '"clinical_pearl": "La HVI es daño de órgano blanco en HTA.", '
            '"rubric_criteria": ["Sobrecarga de presión", "Daño de órgano blanco"]}'
        ),
        model_used="gemini-3.8-flash",
        fallback_occurred=False,
        attempts=[],
    )
    fake_eval = LLMGenerationResult(
        text=(
            '{"fisiopatologia_score": 1.8, "correlacion_clinica_score": 1.7, '
            '"strengths": ["Identifica ley de Laplace"], '
            '"omissions": ["Falta mencionar disfunción diastólica"], '
            '"feedback": "Razonamiento sólido sobre sobrecarga sistólica."}'
        ),
        model_used="gemini-3.8-flash",
        fallback_occurred=False,
        attempts=[],
    )

    with patch("modules.anatomy.service.llm_gateway.generate", return_value=fake_gen):
        gen_resp = client.post(
            "/api/anatomy/quiz/generate",
            json={"organ_id": "heart", "exclude_ids": [], "mode": "ai_generated", "difficulty": "Avanzado"},
        )
    assert gen_resp.status_code == 200
    q = gen_resp.json()
    assert q["question_id"].startswith("ai_heart_")
    assert q["source_type"] == "ai_generated"
    assert q["model_used"] == "gemini-3.8-flash"

    with patch("modules.anatomy.service.llm_gateway.generate", return_value=fake_eval):
        eval_resp = client.post(
            "/api/anatomy/quiz/evaluate",
            json={
                "organ_id": "heart",
                "question_id": q["question_id"],
                "selected_structure_id": "Heart_LV",
                "student_explanation": "La poscarga sistémica crónica genera hipertrofia concéntrica por ley de Laplace.",
            },
        )
    assert eval_resp.status_code == 200
    ev = eval_resp.json()
    assert ev["evaluation_mode"] == "llm_rubric"
    assert ev["reasoning_evaluated"] is True
    assert ev["reasoning_score"] == 3.5
    assert ev["model_used"] == "gemini-3.8-flash"
    assert len(ev["strengths"]) == 1
    assert len(ev["omissions"]) == 1


def test_curated_quiz_bank_no_fabricated_gpc_titles():
    from modules.anatomy.knowledge_base import HEART_QUIZ_BANK
    from modules.anatomy.knowledge_base_lungs import LUNGS_QUIZ_BANK

    for item in [*HEART_QUIZ_BANK, *LUNGS_QUIZ_BANK]:
        ref = item["gpc_reference"]
        if item["evidence_source_type"] == "clinical_anatomy":
            assert not ref.upper().startswith("GPC "), f"Cita GPC inventada detectada: {ref}"
        else:
            assert "GPC Ecuador" in ref


def test_anatomy_engine_status_endpoint():
    resp = client.get("/api/anatomy/status")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data["llm_configured"], bool)
    assert data["provider"] in ("gemini", "openai_compatible")
    assert "circuit_status" in data
    assert isinstance(data["rag_available"], bool)
    # Garantizar que jamás se filtren secretos en la respuesta
    assert "api_key" not in str(data).lower()


def test_stream_tutor_reports_actual_fallback_model_and_strict_gpc_filter():
    def fake_stream(*args, **kwargs):
        meta = kwargs.get("stream_meta")
        if isinstance(meta, dict):
            meta["model_used"] = "gemini-3.5-flash-fallback"
            meta["fallback_occurred"] = True
        yield "El nodo sinoauricular inicia la despolarización auricular en la aurícula derecha. "
        yield '[[DIRECTIVES:[{"action":"focus_structure","target":"Heart_Conduction_System"}]]]'

    with patch("modules.anatomy.service.llm_gateway.generate_stream", side_effect=fake_stream):
        resp = client.post(
            "/api/anatomy/tutor/stream",
            json={
                "organ_id": "heart",
                "question": "Muestra el sistema de conducción eléctrica y su relación con el ECG",
                "selected_structure_id": None,
                "pathology_mode": "normal",
                "bpm": 72,
                "cutaway_active": False,
                "explode_amount": 0.0,
                "socratic_mode": False,
                "history": [],
            },
        )
    assert resp.status_code == 200
    body = resp.text
    assert '"model_used": "gemini-3.5-flash-fallback"' in body
    assert '"fallback_occurred": true' in body
    assert '"evidence_source_type": "clinical_anatomy"' in body
    assert '"cita_normativa"' not in body


def test_stream_tutor_intent_aware_fallback_on_fatal_llm_error():
    from core.llm_gateway import FatalLLMException

    with patch(
        "modules.anatomy.service.llm_gateway.generate_stream",
        side_effect=FatalLLMException("GEMINI_API_KEY no está configurada"),
    ):
        resp = client.post(
            "/api/anatomy/tutor/stream",
            json={
                "organ_id": "heart",
                "question": "Separa las secciones del corazón para ver las válvulas y el tabique interventricular",
                "selected_structure_id": None,
                "pathology_mode": "normal",
                "bpm": 72,
                "cutaway_active": False,
                "explode_amount": 0.0,
                "socratic_mode": False,
                "history": [],
            },
        )
    assert resp.status_code == 200
    body = resp.text
    assert '"inference_mode": "deterministic_fallback"' in body
    assert '"fallback_reason": "llm_not_configured"' in body
    assert '"action": "set_explode"' in body
    assert '"Heart_Septum"' in body


def test_quiz_attempt_persistence_and_telemetry_summary_metrics():
    eval_resp = client.post(
        "/api/anatomy/quiz/evaluate",
        json={
            "organ_id": "heart",
            "question_id": "heart_q_08",
            "selected_structure_id": "Heart_Valve_Mitral",
            "student_explanation": "",
        },
    )
    assert eval_resp.status_code == 200
    ev = eval_resp.json()
    assert ev["attempt_id"] is not None
    assert ev["is_structure_correct"] is True

    from auth.security import create_access_token, DEMO_USERS_DB
    docente_token = create_access_token(DEMO_USERS_DB["docente@ateneo.edu.ec"])
    headers = {"Authorization": f"Bearer {docente_token}"}

    sum_resp = client.get("/api/anatomy/telemetry/summary?organ_id=heart", headers=headers)
    assert sum_resp.status_code == 200
    summary = sum_resp.json()
    assert summary["total_quiz_attempts"] >= 1
    assert summary["avg_spatial_score"] is not None


def test_stream_tutor_knowledge_mode_anatomy_only_bypasses_rag():
    def fake_stream(*args, **kwargs):
        yield "El lóbulo superior derecho posee los segmentos apical, posterior y anterior."

    with patch("rag.retriever.retrieve_top_k_chunks") as mock_retrieve, patch(
        "modules.anatomy.service.llm_gateway.generate_stream", side_effect=fake_stream
    ):
        resp = client.post(
            "/api/anatomy/tutor/stream",
            json={
                "organ_id": "lungs",
                "question": "¿Por qué la tuberculosis post-primaria prefiere el lóbulo superior derecho según la GPC?",
                "selected_structure_id": "Lung_RUL",
                "pathology_mode": "tb_apical",
                "respiratory_rate": 22,
                "knowledge_mode": "anatomy_only",
                "history": [],
            },
        )
    assert resp.status_code == 200
    mock_retrieve.assert_not_called()
    body = resp.text
    assert '"knowledge_mode": "anatomy_only"' in body
    assert '"inference_mode": "llm_only"' in body
    assert '"evidence_source_type": "clinical_anatomy"' in body
    assert '"cita_normativa"' not in body


def test_stream_tutor_knowledge_mode_gpc_rag_forces_organ_filtered_retrieval():
    def fake_stream(*args, **kwargs):
        yield "La consolidación del lóbulo medio derecho genera signo de la silueta cardíaca."

    fake_chunks = [
        {
            "guia_fuente": "GPC Neumonía Adquirida en la Comunidad (MSP Ecuador)",
            "pagina": 24,
            "texto": "La radiografía de tórax confirma consolidación parenquimatosa en NAC.",
        }
    ]
    with patch("rag.retriever.retrieve_top_k_chunks", return_value=fake_chunks) as mock_retrieve, patch(
        "modules.anatomy.service.llm_gateway.generate_stream", side_effect=fake_stream
    ):
        resp = client.post(
            "/api/anatomy/tutor/stream",
            json={
                "organ_id": "lungs",
                "question": "Explica la anatomía del lóbulo medio derecho",
                "selected_structure_id": "Lung_RML",
                "pathology_mode": "normal",
                "respiratory_rate": 16,
                "knowledge_mode": "gpc_rag",
                "history": [],
            },
        )
    assert resp.status_code == 200
    mock_retrieve.assert_called_once()
    body = resp.text
    assert '"knowledge_mode": "gpc_rag"' in body
    assert '"inference_mode": "llm_rag"' in body
    assert '"evidence_source_type": "gpc_ecuador"' in body
    assert '"pagina": 24' in body
