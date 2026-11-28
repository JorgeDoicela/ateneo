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
