import uuid
from fastapi.testclient import TestClient
from main import app
from core.database import SessionLocal, init_database
from models.schemas import UserResponse, UserRole
from modules.auth.models import UserModel, UserConsentModel
from core.security import get_password_hash, create_access_token

client = TestClient(app)


def _create_user_in_tenant(tenant_id: str, rol: str = "alumno"):
    init_database()
    uid = f"usr_cns_{uuid.uuid4().hex[:8]}"
    email = f"{uid}@{ 'uce.edu.ec' if tenant_id == 'tenant_uce' else 'ateneo.edu.ec' }"
    with SessionLocal() as db:
        u = UserModel(
            id=uid,
            email=email,
            nombre=f"Usuario Consentimiento {uid}",
            rol=rol,
            hashed_password=get_password_hash("ClaveSegura123!"),
            activo=True,
            tenant_id=tenant_id,
            terminos_aceptados=False,
        )
        db.add(u)
        db.commit()
        db.refresh(u)
        token = create_access_token(u)
    return uid, email, token


def test_consent_rejects_partial_clauses_and_records_forensic_entry_per_tenant():
    uid, email, token = _create_user_in_tenant("tenant_uce", rol="alumno")
    headers = {"Authorization": f"Bearer {token}", "User-Agent": "AteneoTestAgent/1.0"}

    # 1. Estado inicial: sin consentimiento
    st0 = client.get("/api/auth/consent/status", headers=headers)
    assert st0.status_code == 200
    d0 = st0.json()
    assert d0["tenant_id"] == "tenant_uce"
    assert d0["has_valid_consent"] is False
    assert d0["history"] == []

    # 2. Rechazar si falta una cláusula obligatoria
    bad = client.post(
        "/api/auth/accept-terms",
        headers=headers,
        json={
            "version_terminos": "v1.0-investigacion-2026",
            "acepta_investigacion": True,
            "acepta_tratamiento_datos": False,
        },
    )
    assert bad.status_code == 400

    # 3. Aceptación válida con evidencia forense (IP, User-Agent, SHA-256, tenant_id)
    ok = client.post(
        "/api/auth/accept-terms",
        headers={**headers, "X-Forwarded-For": "181.196.10.22"},
        json={
            "version_terminos": "v1.0-investigacion-2026",
            "acepta_investigacion": True,
            "acepta_tratamiento_datos": True,
        },
    )
    assert ok.status_code == 200
    user_out = ok.json()
    assert user_out["terminos_aceptados"] is True
    assert user_out["tenant_id"] == "tenant_uce"

    # 4. Consultar estado e historial inmutable en user_consents
    st1 = client.get("/api/auth/consent/status", headers=headers)
    assert st1.status_code == 200
    d1 = st1.json()
    assert d1["has_valid_consent"] is True
    assert len(d1["history"]) == 1
    rec = d1["latest_consent"]
    assert rec["tenant_id"] == "tenant_uce"
    assert rec["user_email"] == email
    assert rec["status"] == "accepted"
    assert rec["ip_address"] == "181.196.10.22"
    assert "AteneoTestAgent" in (rec["user_agent"] or "")
    assert len(rec["document_hash_sha256"]) == 64

    # 5. Revocación LOPDP (Derecho ARCO)
    rev = client.post(
        "/api/auth/consent/revoke",
        headers=headers,
        json={"reason": "Solicitud voluntaria de baja del estudio piloto"},
    )
    assert rev.status_code == 200
    d_rev = rev.json()
    assert d_rev["has_valid_consent"] is False
    assert d_rev["history"][0]["status"] == "revoked"
    assert d_rev["history"][0]["revoked_at"] is not None

    # Confirmar sincronización atómica en /api/auth/me
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["terminos_aceptados"] is False


def test_admin_consent_audit_is_isolated_per_tenant():
    uid_uce, _, tok_uce = _create_user_in_tenant("tenant_uce", rol="alumno")
    uid_def, _, tok_def = _create_user_in_tenant("tenant_default", rol="alumno")
    _, _, tok_admin = _create_user_in_tenant("tenant_default", rol="administrador")

    client.post(
        "/api/auth/accept-terms",
        headers={"Authorization": f"Bearer {tok_uce}"},
        json={"version_terminos": "v1.0-investigacion-2026", "acepta_investigacion": True, "acepta_tratamiento_datos": True},
    )
    client.post(
        "/api/auth/accept-terms",
        headers={"Authorization": f"Bearer {tok_def}"},
        json={"version_terminos": "v1.0-investigacion-2026", "acepta_investigacion": True, "acepta_tratamiento_datos": True},
    )

    # Auditoría del tenant UCE: solo contiene registros de tenant_uce
    r_uce = client.get(
        "/api/auth/admin/consents",
        params={"tenant_id": "tenant_uce"},
        headers={"Authorization": f"Bearer {tok_admin}"},
    )
    assert r_uce.status_code == 200
    audit_uce = r_uce.json()
    assert audit_uce["tenant_id"] == "tenant_uce"
    assert all(rec["tenant_id"] == "tenant_uce" for rec in audit_uce["records"])
    assert any(rec["user_id"] == uid_uce for rec in audit_uce["records"])
    assert not any(rec["user_id"] == uid_def for rec in audit_uce["records"])

    # Un alumno no puede acceder a la auditoría administrativa
    r_forb = client.get(
        "/api/auth/admin/consents",
        headers={"Authorization": f"Bearer {tok_uce}"},
    )
    assert r_forb.status_code == 403
