from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse, PlainTextResponse
from sqlalchemy.orm import Session

from auth.security import get_optional_current_user, require_roles
from core.database import get_db
from core.llm_gateway import LLMException
from core.rate_limiter import rate_limit_inference
from models.schemas import UserResponse, UserRole
from rag.security_guard import security_guard
from modules.anatomy.dependencies import get_anatomy_tutor_service
from modules.anatomy.service import AnatomyTutorService
from modules.anatomy.schemas import (
    AnatomyEngineStatusDTO,
    OrganDescriptorDTO,
    OrganSummaryDTO,
    AnatomyTutorRequest,
    AnatomyQuizRequest,
    AnatomyQuizQuestionDTO,
    AnatomyQuizEvaluateRequest,
    AnatomyQuizEvaluateResponse,
    AnatomyTelemetryBatchRequest,
    AnatomyTelemetryBatchResponse,
    AnatomyTelemetrySummaryResponse,
)

router = APIRouter(prefix="", tags=["Anatomía 3D Interactiva"])


@router.get("/status", response_model=AnatomyEngineStatusDTO)
async def get_anatomy_engine_status(
    service: AnatomyTutorService = Depends(get_anatomy_tutor_service),
):
    """Retorna el estado operativo seguro del motor IA y RAG del estudio anatómico 3D."""
    return service.get_engine_status()


@router.get("/organs", response_model=List[OrganSummaryDTO])
async def list_available_organs(
    service: AnatomyTutorService = Depends(get_anatomy_tutor_service),
):
    """Lista todos los órganos anatómicos 3D disponibles en Ateneo+."""
    return service.list_organs()


@router.get("/organs/{organ_id}", response_model=OrganDescriptorDTO)
async def get_organ_descriptor(
    organ_id: str,
    service: AnatomyTutorService = Depends(get_anatomy_tutor_service),
):
    """Retorna el descriptor anatómico completo y catálogo de estructuras del órgano."""
    organ = service.get_organ(organ_id)
    if not organ:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Órgano '{organ_id}' no registrado en el atlas anatómico.",
        )
    return organ


@router.post("/tutor/stream", dependencies=[Depends(rate_limit_inference)])
async def stream_anatomy_tutor(
    payload: AnatomyTutorRequest,
    _user: UserResponse | None = Depends(get_optional_current_user),
    service: AnatomyTutorService = Depends(get_anatomy_tutor_service),
):
    """Transmite en vivo (SSE) la explicación anatómica-clínica del Tutor IA y directivas 3D."""
    organ = service.get_organ(payload.organ_id)
    if not organ:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Órgano '{payload.organ_id}' no soportado.",
        )

    scan = security_guard.inspect_input(payload.question)
    if not scan.is_safe:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Consulta rechazada por política de seguridad clínica del tutor anatómico.",
        )
    payload.question = scan.sanitized_text

    return StreamingResponse(
        service.stream_tutor_response(payload),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/quiz/generate", response_model=AnatomyQuizQuestionDTO)
async def generate_anatomy_quiz(
    payload: AnatomyQuizRequest,
    _user: UserResponse | None = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
    service: AnatomyTutorService = Depends(get_anatomy_tutor_service),
):
    """Genera un reto clínico-anatómico (banco validado o generación dinámica con IA + RAG)."""
    try:
        question = service.generate_quiz_question(
            organ_id=payload.organ_id,
            exclude_ids=payload.exclude_ids,
            difficulty=payload.difficulty,
            mode=payload.mode,
            db=db,
        )
    except LLMException as err:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"El generador de retos IA no está disponible en este momento: {err}",
        ) from err

    if not question:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No existen preguntas de evaluación para el órgano '{payload.organ_id}'.",
        )
    return question


@router.post("/quiz/evaluate", response_model=AnatomyQuizEvaluateResponse, dependencies=[Depends(rate_limit_inference)])
async def evaluate_anatomy_quiz(
    payload: AnatomyQuizEvaluateRequest,
    user: UserResponse | None = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
    service: AnatomyTutorService = Depends(get_anatomy_tutor_service),
):
    """Evalúa la selección 3D del estudiante y su justificación clínica con rúbrica analítica."""
    if payload.student_explanation:
        scan = security_guard.inspect_input(payload.student_explanation)
        if not scan.is_safe:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Justificación rechazada por política de seguridad clínica.",
            )
        payload.student_explanation = scan.sanitized_text
    result = service.evaluate_quiz(payload, db=db, user_id=user.id if user else None)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Pregunta '{payload.question_id}' no encontrada.",
        )
    return result


@router.post("/telemetry", response_model=AnatomyTelemetryBatchResponse)
async def record_spatial_telemetry(
    payload: AnatomyTelemetryBatchRequest,
    user: UserResponse | None = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
    service: AnatomyTutorService = Depends(get_anatomy_tutor_service),
):
    """Registra lotes de telemetría espacial 3D para investigación educativa (EDM/Hake)."""
    accepted = service.record_telemetry_batch(
        db=db,
        events=payload.events,
        user_id=user.id if user else None,
    )
    return AnatomyTelemetryBatchResponse(accepted=accepted)


@router.get("/telemetry/summary", response_model=AnatomyTelemetrySummaryResponse)
async def get_spatial_telemetry_summary(
    organ_id: Optional[str] = Query(default=None),
    _current_user: UserResponse = Depends(require_roles([UserRole.DOCENTE, UserRole.ADMINISTRADOR])),
    db: Session = Depends(get_db),
    service: AnatomyTutorService = Depends(get_anatomy_tutor_service),
):
    """Retorna métricas agregadas de interacción espacial 3D por órgano y tipo de evento."""
    return service.get_telemetry_summary(db=db, organ_id=organ_id)


@router.get("/telemetry/export.csv")
async def export_spatial_telemetry_csv(
    organ_id: Optional[str] = Query(default=None),
    _current_user: UserResponse = Depends(require_roles([UserRole.DOCENTE, UserRole.ADMINISTRADOR])),
    db: Session = Depends(get_db),
    service: AnatomyTutorService = Depends(get_anatomy_tutor_service),
):
    """Exporta la tabla completa de telemetría espacial 3D en CSV para análisis estadístico."""
    csv_body = service.export_telemetry_csv(db=db, organ_id=organ_id)
    return PlainTextResponse(
        content=csv_body,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="ateneo_anatomy_spatial_telemetry.csv"'
        },
    )
