from typing import List, Optional, Literal, Union, Dict, Any
from pydantic import BaseModel, Field


class SpatialDirectiveDTO(BaseModel):
    """Directiva estructurada que la IA emite para controlar el visor 3D."""
    action: Literal[
        "focus_structure",
        "set_cutaway",
        "set_bpm",
        "set_rr",
        "set_pathology",
        "toggle_layer",
        "set_explode",
        "set_isolate",
    ]
    target: Optional[str] = None
    value: Optional[Union[float, bool, str]] = None


class AnatomyStructureDTO(BaseModel):
    id: str
    name: str
    latin_name: str
    layer: str
    summary: str
    hemodynamics: str
    blood_supply: str
    clinical_correlation: str


class OrganDescriptorDTO(BaseModel):
    id: str
    name: str
    subtitle: str
    model_url: str
    structures: List[AnatomyStructureDTO]


class OrganSummaryDTO(BaseModel):
    id: str
    name: str
    subtitle: str
    model_url: str
    structure_count: int


class AnatomyTutorMessageDTO(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=4000)


class AnatomyTutorRequest(BaseModel):
    organ_id: str = Field(default="heart", max_length=64)
    question: str = Field(..., min_length=2, max_length=2000)
    selected_structure_id: Optional[str] = Field(default=None, max_length=100)
    pathology_mode: str = Field(default="normal", max_length=64)
    bpm: int = Field(default=72, ge=30, le=200)
    respiratory_rate: int = Field(default=16, ge=6, le=50)
    cutaway_active: bool = False
    explode_amount: float = Field(default=0.0, ge=0.0, le=1.0)
    socratic_mode: bool = False
    history: List[AnatomyTutorMessageDTO] = Field(default_factory=list, max_length=12)


class AnatomyQuizRequest(BaseModel):
    organ_id: str = Field(default="heart", max_length=64)
    exclude_ids: List[str] = Field(default_factory=list, max_length=30)


class AnatomyQuizQuestionDTO(BaseModel):
    question_id: str
    organ_id: str
    clinical_vignette: str
    prompt: str
    hint: str
    difficulty: Literal["Básico", "Intermedio", "Avanzado"]
    gpc_reference: str


class AnatomyQuizEvaluateRequest(BaseModel):
    organ_id: str = Field(default="heart", max_length=64)
    question_id: str = Field(..., min_length=2, max_length=100)
    selected_structure_id: str = Field(..., min_length=2, max_length=100)
    student_explanation: str = Field(default="", max_length=2000)


class AnatomyQuizEvaluateResponse(BaseModel):
    is_structure_correct: bool
    score: float = Field(..., ge=0.0, le=10.0)
    expected_structure_id: str
    expected_structure_name: str
    selected_structure_name: str
    feedback: str
    clinical_pearl: str
    gpc_citation: str
    xp_awarded: int = 0
    directives: List[SpatialDirectiveDTO] = Field(default_factory=list)


class AnatomyTelemetryEventIn(BaseModel):
    session_id: str = Field(..., min_length=4, max_length=64)
    organ_id: str = Field(..., max_length=32)
    event_type: Literal[
        "session_start",
        "organ_switch",
        "structure_select",
        "structure_dwell",
        "explode_change",
        "isolate_toggle",
        "cutaway_toggle",
        "xray_toggle",
        "pathology_change",
        "auscultation_toggle",
        "tutor_question",
        "quiz_attempt",
    ]
    structure_id: Optional[str] = Field(default=None, max_length=80)
    explode_amount: float = Field(default=0.0, ge=0.0, le=1.0)
    cutaway_active: bool = False
    isolate_active: bool = False
    pathology_mode: str = Field(default="normal", max_length=48)
    socratic_mode: bool = False
    dwell_ms: Optional[int] = Field(default=None, ge=0, le=3600000)
    is_correct: Optional[bool] = None
    score: Optional[float] = Field(default=None, ge=0.0, le=10.0)
    metadata: Optional[Dict[str, Any]] = None


class AnatomyTelemetryBatchRequest(BaseModel):
    events: List[AnatomyTelemetryEventIn] = Field(..., min_length=1, max_length=100)


class AnatomyTelemetryBatchResponse(BaseModel):
    accepted: int


class AnatomyTelemetrySummaryResponse(BaseModel):
    total_events: int
    unique_sessions: int
    by_organ: Dict[str, int]
    by_event_type: Dict[str, int]
    quiz_accuracy_rate: Optional[float] = None
    avg_dwell_ms: Optional[float] = None
    explode_usage_events: int
    socratic_usage_events: int
