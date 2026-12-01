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
