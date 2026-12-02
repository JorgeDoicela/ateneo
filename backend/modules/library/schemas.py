from typing import List, Optional
from pydantic import BaseModel, Field


class RelatedCaseSummaryDTO(BaseModel):
    id: str
    titulo: str
    categoria: str = ""
    dificultad: str = ""


class AcademicLevelSummaryDTO(BaseModel):
    level: int = Field(..., ge=1, le=4)
    code: str
    name: str
    semester_range: str
    short_label: str
    description: str
    document_count: int = 0
    total_pages: int = 0
    areas: List[str] = Field(default_factory=list)


class LibraryDocumentDTO(BaseModel):
    id: str
    title: str
    subtitle: str
    filename: str
    relative_path: str
    pdf_url: str
    available_on_disk: bool
    level: int = Field(..., ge=1, le=4)
    level_name: str
    semester_range: str
    area: str
    issuer: str
    country: str
    year: int
    pages: int
    size_mb: float
    cie10_codes: List[str] = Field(default_factory=list)
    competencies: List[str] = Field(default_factory=list)
    related_case_ids: List[str] = Field(default_factory=list)
    related_cases: List[RelatedCaseSummaryDTO] = Field(default_factory=list)
    rag_indexed: bool = False


class LibraryCatalogResponseDTO(BaseModel):
    schema_version: str
    country: str
    issuer_authority: str
    total_documents: int
    total_pages: int
    available_areas: List[str]
    levels: List[AcademicLevelSummaryDTO]
    documents: List[LibraryDocumentDTO]


class LibrarySemanticHitDTO(BaseModel):
    chunk_id: str
    document_id: Optional[str] = None
    document_title: str
    filename: str
    level: Optional[int] = None
    level_name: Optional[str] = None
    semester_range: Optional[str] = None
    area: Optional[str] = None
    page: int = 1
    score: float = 0.0
    snippet: str
    pdf_url: Optional[str] = None
    pdf_page_url: Optional[str] = None


class LibrarySearchResponseDTO(BaseModel):
    query: str
    engine: str
    level_filter: Optional[int] = None
    total_hits: int
    hits: List[LibrarySemanticHitDTO]
