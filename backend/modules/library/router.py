from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status

from modules.library.schemas import (
    AcademicLevelSummaryDTO,
    LibraryCatalogResponseDTO,
    LibraryDocumentDTO,
    LibrarySearchResponseDTO,
)
from modules.library.service import LibraryService, get_library_service
from rag.security_guard import security_guard

router = APIRouter(prefix="/library", tags=["Biblioteca Clínica Curricular (GPC Ecuador)"])


@router.get("/levels", response_model=List[AcademicLevelSummaryDTO])
async def get_academic_levels(
    service: LibraryService = Depends(get_library_service),
):
    """Retorna la taxonomía curricular de 4 niveles (Semestres 1-12 / CACES) y su cobertura real."""
    return service.list_levels()


@router.get("/documents", response_model=LibraryCatalogResponseDTO)
async def list_library_documents(
    level: Optional[int] = Query(default=None, ge=1, le=4, description="Nivel académico (1-4)"),
    area: Optional[str] = Query(default=None, description="Área médica o especialidad"),
    q: Optional[str] = Query(default=None, max_length=160, description="Filtro textual por título, CIE-10 o competencia"),
    rag_only: bool = Query(default=False, description="Solo documentos indexados en ChromaDB v3"),
    only_available: bool = Query(default=False, description="Solo PDFs verificados en disco"),
    service: LibraryService = Depends(get_library_service),
):
    """Lista los documentos oficiales reales de medicina de Ecuador filtrables por nivel y área."""
    return service.list_documents(
        level=level,
        area=area,
        query=q,
        rag_only=rag_only,
        only_available=only_available,
    )


@router.get("/documents/{doc_id}", response_model=LibraryDocumentDTO)
async def get_library_document(
    doc_id: str,
    service: LibraryService = Depends(get_library_service),
):
    """Retorna la ficha técnica completa de un documento oficial y sus casos clínicos vinculados."""
    doc = service.get_document(doc_id)
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Documento normativo '{doc_id}' no encontrado en la biblioteca clínica.",
        )
    return doc


@router.get("/search", response_model=LibrarySearchResponseDTO)
async def semantic_search_library(
    q: str = Query(..., min_length=3, max_length=240, description="Consulta clínica para búsqueda semántica RAG v3"),
    level: Optional[int] = Query(default=None, ge=1, le=4, description="Filtrar resultados por nivel académico"),
    top_k: int = Query(default=8, ge=1, le=15),
    service: LibraryService = Depends(get_library_service),
):
    """Ejecuta búsqueda semántica híbrida (Ateneo-BGE-M3 v3 + BM25 + RRF) devolviendo documento y página exacta."""
    scan = security_guard.inspect_input(q)
    if not scan.is_safe:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Consulta rechazada por política de seguridad clínica.",
        )
    return service.semantic_search(query=scan.sanitized_text, level=level, top_k=top_k)
