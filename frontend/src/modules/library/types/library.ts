export interface RelatedCaseSummary {
  id: string;
  titulo: string;
  categoria: string;
  dificultad: string;
}

export interface AcademicLevelSummary {
  level: number;
  code: string;
  name: string;
  semester_range: string;
  short_label: string;
  description: string;
  document_count: number;
  total_pages: number;
  areas: string[];
}

export interface LibraryDocument {
  id: string;
  title: string;
  subtitle: string;
  filename: string;
  relative_path: string;
  pdf_url: string;
  available_on_disk: boolean;
  level: number;
  level_name: string;
  semester_range: string;
  area: string;
  issuer: string;
  country: string;
  year: number;
  pages: number;
  size_mb: number;
  cie10_codes: string[];
  competencies: string[];
  related_case_ids: string[];
  related_cases: RelatedCaseSummary[];
  rag_indexed: boolean;
}

export interface LibraryCatalogResponse {
  schema_version: string;
  country: string;
  issuer_authority: string;
  total_documents: number;
  total_pages: number;
  available_areas: string[];
  levels: AcademicLevelSummary[];
  documents: LibraryDocument[];
}

export interface LibrarySemanticHit {
  chunk_id: string;
  document_id: string | null;
  document_title: string;
  filename: string;
  level: number | null;
  level_name: string | null;
  semester_range: string | null;
  area: string | null;
  page: number;
  score: number;
  snippet: string;
  pdf_url: string | null;
  pdf_page_url: string | null;
}

export interface LibrarySearchResponse {
  query: string;
  engine: string;
  level_filter: number | null;
  total_hits: number;
  hits: LibrarySemanticHit[];
}
