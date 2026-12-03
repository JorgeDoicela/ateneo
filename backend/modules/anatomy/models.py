import uuid
import datetime
from sqlalchemy import Column, String, Float, Boolean, Integer, Text, Index
from core.database import Base, SafeDateTime


class AnatomySpatialEventModel(Base):
    """
    Registro longitudinal de telemetría espacial para investigación en IA y Educación Médica.
    Captura patrones de exploración 3D (despiece, aislamiento, corte, tiempos de permanencia,
    consultas al tutor socrático y precisión en quiz 3D) para análisis estadístico (EDM / Hake).
    """
    __tablename__ = "anatomy_spatial_events"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id = Column(String(64), nullable=False, index=True)
    user_id = Column(String(64), nullable=True, index=True)
    organ_id = Column(String(32), nullable=False, index=True)
    event_type = Column(String(48), nullable=False, index=True)
    structure_id = Column(String(80), nullable=True, index=True)
    explode_amount = Column(Float, nullable=False, default=0.0)
    cutaway_active = Column(Boolean, nullable=False, default=False)
    isolate_active = Column(Boolean, nullable=False, default=False)
    pathology_mode = Column(String(48), nullable=False, default="normal")
    socratic_mode = Column(Boolean, nullable=False, default=False)
    dwell_ms = Column(Integer, nullable=True)
    is_correct = Column(Boolean, nullable=True)
    score = Column(Float, nullable=True)
    metadata_json = Column(Text, nullable=True)
    created_at = Column(
        SafeDateTime,
        nullable=False,
        default=lambda: datetime.datetime.now(datetime.timezone.utc),
        index=True,
    )

    __table_args__ = (
        Index("ix_anatomy_events_organ_type", "organ_id", "event_type"),
    )


class AnatomyGeneratedQuestionModel(Base):
    """
    Persistencia de retos clínico-anatómicos 3D generados dinámicamente por IA + RAG.
    Garantiza reproducibilidad, trazabilidad del modelo LLM y evaluación consistente
    incluso tras reinicios del servidor.
    """
    __tablename__ = "anatomy_generated_questions"

    question_id = Column(String(64), primary_key=True)
    organ_id = Column(String(32), nullable=False, index=True)
    expected_structure_id = Column(String(80), nullable=False)
    clinical_vignette = Column(Text, nullable=False)
    prompt = Column(Text, nullable=False)
    hint = Column(Text, nullable=False)
    difficulty = Column(String(24), nullable=False, default="Intermedio")
    evidence_source_type = Column(String(32), nullable=False, default="clinical_anatomy")
    gpc_reference = Column(String(255), nullable=False)
    clinical_pearl = Column(Text, nullable=False)
    rubric_criteria_json = Column(Text, nullable=True)
    requires_internal_view = Column(Boolean, nullable=False, default=False)
    model_used = Column(String(80), nullable=True)
    created_at = Column(
        SafeDateTime,
        nullable=False,
        default=lambda: datetime.datetime.now(datetime.timezone.utc),
        index=True,
    )


class AnatomyQuizAttemptModel(Base):
    """
    Registro autoritativo de intentos evaluados en Práctica 3D de Anatomía.
    Separa puntuación espacial (identificación 3D) de razonamiento fisiopatológico
    (rúbrica IA) para análisis psicométrico y de investigación educativa.
    """
    __tablename__ = "anatomy_quiz_attempts"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(64), nullable=True, index=True)
    organ_id = Column(String(32), nullable=False, index=True)
    question_id = Column(String(64), nullable=False, index=True)
    source_type = Column(String(24), nullable=False, default="curated")
    expected_structure_id = Column(String(80), nullable=False)
    selected_structure_id = Column(String(80), nullable=False)
    is_structure_correct = Column(Boolean, nullable=False)
    spatial_score = Column(Float, nullable=False, default=0.0)
    reasoning_score = Column(Float, nullable=True)
    final_score = Column(Float, nullable=False, default=0.0)
    evaluation_mode = Column(String(40), nullable=False, default="spatial_only")
    model_used = Column(String(80), nullable=True)
    student_explanation = Column(Text, nullable=True)
    gpc_citation = Column(String(255), nullable=True)
    xp_awarded = Column(Integer, nullable=False, default=0)
    created_at = Column(
        SafeDateTime,
        nullable=False,
        default=lambda: datetime.datetime.now(datetime.timezone.utc),
        index=True,
    )

    __table_args__ = (
        Index("ix_anatomy_attempts_organ_user", "organ_id", "user_id"),
    )
