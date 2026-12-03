from sqlalchemy import Column, String, Boolean, Integer, Text, ForeignKey, Index, func
from core.database import Base, SafeDateTime


class TenantModel(Base):
    """
    Entidad relacional persistida de Institución / Tenant (Universidad, Hospital o Red de Salud).
    Agnóstica de motor (SQLite en desarrollo con modo WAL / PostgreSQL en producción).
    Permite particionado lógico y gobernanza multi-institucional.
    """
    __tablename__ = "tenants"

    id = Column(String(50), primary_key=True, index=True)
    codigo = Column(String(50), unique=True, nullable=False, index=True)
    nombre_institucional = Column(String(200), nullable=False)
    dominio_email = Column(String(100), nullable=False, index=True)
    gpc_activas_json = Column(Text, nullable=False, default="[]")
    consent_version_vigente = Column(
        String(50),
        nullable=False,
        default="v1.0-investigacion-2026",
        server_default="v1.0-investigacion-2026",
    )
    activo = Column(Boolean, nullable=False, default=True)
    created_at = Column(SafeDateTime, server_default=func.now(), nullable=False)
    updated_at = Column(SafeDateTime, server_default=func.now(), onupdate=func.now(), nullable=False)


class UserModel(Base):
    """
    Entidad relacional persistida de usuarios e identidades del sistema Ateneo+.
    Agnóstica de motor (SQLite en desarrollo con modo WAL / PostgreSQL en producción).
    """
    __tablename__ = "users"

    id = Column(String(100), primary_key=True, index=True)
    email = Column(String(150), unique=True, nullable=False, index=True)
    nombre = Column(String(200), nullable=False)
    rol = Column(String(50), nullable=False, default="alumno")
    hashed_password = Column(String(255), nullable=False)
    activo = Column(Boolean, nullable=False, default=True)
    tenant_id = Column(
        String(50),
        ForeignKey("tenants.id", ondelete="RESTRICT"),
        nullable=False,
        default="tenant_default",
        server_default="tenant_default",
        index=True
    )
    last_login_at = Column(SafeDateTime, nullable=True)
    login_count = Column(Integer, nullable=False, default=0, server_default="0")
    failed_login_attempts = Column(Integer, nullable=False, default=0, server_default="0")
    locked_until = Column(SafeDateTime, nullable=True)
    email_verified = Column(Boolean, nullable=False, default=False, server_default="0")
    terminos_aceptados = Column(Boolean, nullable=False, default=False, server_default="0")
    fecha_terminos_aceptados = Column(SafeDateTime, nullable=True)
    version_terminos = Column(String(50), nullable=True, default="v1.0-investigacion-2026", server_default="v1.0-investigacion-2026")
    created_at = Column(SafeDateTime, server_default=func.now(), nullable=False)


class UserSessionModel(Base):
    """
    Entidad persistida para el control y revocación de sesiones activas (Token Blacklist / JTI).
    Garantiza el cierre de sesión real y rastreo de accesos concurrentes por IP y User-Agent.
    """
    __tablename__ = "user_sessions"

    id = Column(String(64), primary_key=True, index=True)  # Claim criptográfico JTI (UUID v4)
    user_id = Column(String(100), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    tenant_id = Column(String(50), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    ip_address = Column(String(45), nullable=True)
    user_agent = Column(String(255), nullable=True)
    is_revoked = Column(Boolean, nullable=False, default=False, server_default="0", index=True)
    expires_at = Column(SafeDateTime, nullable=False)
    created_at = Column(SafeDateTime, server_default=func.now(), nullable=False)


class MagicLinkTokenModel(Base):
    """
    Entidad persistida para la emisión, validación y control de Magic Links e Invitaciones.
    Almacena únicamente el hash SHA-256 del token plano para prevenir compromisos de seguridad
    en caso de exportación o fuga de base de datos.
    """
    __tablename__ = "magic_link_tokens"

    id = Column(String(64), primary_key=True, index=True)
    token_hash = Column(String(64), unique=True, nullable=False, index=True)
    email = Column(String(150), nullable=True, index=True)
    recipient_name = Column(String(150), nullable=True)
    rol = Column(String(50), nullable=False, default="alumno")
    tenant_id = Column(String(50), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    target_path = Column(String(255), nullable=False, default="/cases")
    cohorte_id = Column(String(50), nullable=True, default="general")
    restrict_domain = Column(Boolean, nullable=False, default=False, server_default="0")
    
    expires_at = Column(SafeDateTime, nullable=False, index=True)
    max_uses = Column(Integer, nullable=False, default=1, server_default="1")
    used_count = Column(Integer, nullable=False, default=0, server_default="0")
    is_revoked = Column(Boolean, nullable=False, default=False, server_default="0", index=True)
    
    created_by_user_id = Column(String(100), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    created_at = Column(SafeDateTime, server_default=func.now(), nullable=False)


class UserConsentModel(Base):
    """
    Registro de auditoría legal e inmutable de Consentimiento Informado y LOPDP por usuario y tenant.
    Cada aceptación o revocación genera trazabilidad forense completa (versión, hash SHA-256 del texto
    legal, cláusulas aceptadas, IP, User-Agent y marcas de tiempo UTC) aislada por `tenant_id`.
    """
    __tablename__ = "user_consents"
    __table_args__ = (
        Index("ix_user_consents_tenant_user", "tenant_id", "user_id"),
        Index("ix_user_consents_tenant_status", "tenant_id", "status"),
    )

    id = Column(String(64), primary_key=True, index=True)
    user_id = Column(String(100), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    tenant_id = Column(String(50), ForeignKey("tenants.id", ondelete="RESTRICT"), nullable=False, index=True)
    user_email = Column(String(150), nullable=False)
    user_rol = Column(String(50), nullable=False)
    document_version = Column(String(50), nullable=False, index=True)
    document_hash_sha256 = Column(String(64), nullable=False)
    accepted_research_clause = Column(Boolean, nullable=False, default=True)
    accepted_lopdp_clause = Column(Boolean, nullable=False, default=True)
    status = Column(String(20), nullable=False, default="accepted", server_default="accepted")
    ip_address = Column(String(45), nullable=True)
    user_agent = Column(String(255), nullable=True)
    accepted_at = Column(SafeDateTime, server_default=func.now(), nullable=False)
    revoked_at = Column(SafeDateTime, nullable=True)
    revocation_reason = Column(Text, nullable=True)


