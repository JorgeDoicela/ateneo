from __future__ import annotations

import json
import os
import re
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import quote

from core.logger import get_logger
from modules.library.schemas import (
    AcademicLevelSummaryDTO,
    LibraryCatalogResponseDTO,
    LibraryDocumentDTO,
    LibrarySearchResponseDTO,
    LibrarySemanticHitDTO,
    RelatedCaseSummaryDTO,
)

logger = get_logger("ateneo.library.service")

BACKEND_ROOT = Path(__file__).resolve().parent.parent.parent
CATALOG_PATH = BACKEND_ROOT / "data" / "library_catalog.json"
RAW_PDFS_ROOT = BACKEND_ROOT / "data" / "raw_pdfs"
CASES_PATH = BACKEND_ROOT / "cases_data" / "cases.json"


def _normalize(text: str) -> str:
    s = unicodedata.normalize("NFKD", text or "")
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", s.strip().lower())


def _stem_key(filename: str) -> str:
    base = os.path.basename(filename or "")
    stem = os.path.splitext(base)[0]
    return re.sub(r"[^a-z0-9]+", "", _normalize(stem))


class LibraryService:
    """Servicio de dominio para la Biblioteca Clínica Curricular de Ecuador (MSP / GPC)."""

    def __init__(
        self,
        catalog_path: Path = CATALOG_PATH,
        raw_pdfs_root: Path = RAW_PDFS_ROOT,
        cases_path: Path = CASES_PATH,
    ) -> None:
        self._catalog_path = catalog_path
        self._raw_pdfs_root = raw_pdfs_root
        self._cases_path = cases_path
        self._catalog_raw: Optional[Dict[str, Any]] = None
        self._cases_by_id: Dict[str, RelatedCaseSummaryDTO] = {}
        self._docs_cache: List[LibraryDocumentDTO] = []
        self._docs_by_id: Dict[str, LibraryDocumentDTO] = {}
        self._docs_by_stem: Dict[str, LibraryDocumentDTO] = {}
        self._non_rag_pages_cache: Optional[List[Dict[str, Any]]] = None
        self._load()

    def _load(self) -> None:
        self._cases_by_id = self._load_cases_index()
        if not self._catalog_path.exists():
            logger.warning(f"Catálogo de biblioteca no encontrado en {self._catalog_path}")
            self._catalog_raw = {
                "schema_version": "1.0.0",
                "country": "Ecuador",
                "issuer_authority": "Ministerio de Salud Pública del Ecuador (MSP)",
                "levels": [],
                "documents": [],
            }
            self._docs_cache = []
            self._docs_by_id = {}
            self._docs_by_stem = {}
            return

        with open(self._catalog_path, "r", encoding="utf-8") as f:
            self._catalog_raw = json.load(f)

        docs: List[LibraryDocumentDTO] = []
        by_id: Dict[str, LibraryDocumentDTO] = {}
        by_stem: Dict[str, LibraryDocumentDTO] = {}

        for raw in self._catalog_raw.get("documents", []):
            rel = str(raw.get("relative_path", "")).replace("\\", "/").lstrip("/")
            abs_pdf = self._raw_pdfs_root / rel
            available = abs_pdf.is_file()
            pdf_url = f"/static/pdfs/{quote(rel, safe='/')}"

            related_cases: List[RelatedCaseSummaryDTO] = []
            for cid in raw.get("related_case_ids", []):
                if cid in self._cases_by_id:
                    related_cases.append(self._cases_by_id[cid])

            dto = LibraryDocumentDTO(
                id=raw["id"],
                title=raw["title"],
                subtitle=raw["subtitle"],
                filename=raw["filename"],
                relative_path=rel,
                pdf_url=pdf_url,
                available_on_disk=available,
                level=int(raw["level"]),
                level_name=raw["level_name"],
                semester_range=raw["semester_range"],
                area=raw["area"],
                issuer=raw.get("issuer", "Ministerio de Salud Pública del Ecuador (MSP)"),
                country=raw.get("country", "Ecuador"),
                year=int(raw.get("year", 2017)),
                pages=int(raw.get("pages", 0)),
                size_mb=float(raw.get("size_mb", 0.0)),
                cie10_codes=list(raw.get("cie10_codes", [])),
                competencies=list(raw.get("competencies", [])),
                related_case_ids=list(raw.get("related_case_ids", [])),
                related_cases=related_cases,
                rag_indexed=bool(raw.get("rag_indexed", False)),
            )
            docs.append(dto)
            by_id[dto.id] = dto
            by_stem[_stem_key(dto.filename)] = dto

        self._docs_cache = docs
        self._docs_by_id = by_id
        self._docs_by_stem = by_stem

    def _load_cases_index(self) -> Dict[str, RelatedCaseSummaryDTO]:
        if not self._cases_path.exists():
            return {}
        try:
            with open(self._cases_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            raw_list = data.get("cases", []) if isinstance(data, dict) else data
            index: Dict[str, RelatedCaseSummaryDTO] = {}
            for item in raw_list:
                if not isinstance(item, dict) or "id" not in item:
                    continue
                index[str(item["id"])] = RelatedCaseSummaryDTO(
                    id=str(item["id"]),
                    titulo=str(item.get("titulo", item["id"])),
                    categoria=str(item.get("categoria", "")),
                    dificultad=str(item.get("dificultad", "")),
                )
            return index
        except Exception as err:
            logger.warning(f"No se pudo indexar cases.json para biblioteca: {err}")
            return {}

    def list_levels(self) -> List[AcademicLevelSummaryDTO]:
        raw_levels = (self._catalog_raw or {}).get("levels", [])
        result: List[AcademicLevelSummaryDTO] = []
        for lvl in raw_levels:
            lvl_num = int(lvl["level"])
            lvl_docs = [d for d in self._docs_cache if d.level == lvl_num]
            areas = sorted({d.area for d in lvl_docs})
            result.append(
                AcademicLevelSummaryDTO(
                    level=lvl_num,
                    code=lvl["code"],
                    name=lvl["name"],
                    semester_range=lvl["semester_range"],
                    short_label=lvl["short_label"],
                    description=lvl["description"],
                    document_count=len(lvl_docs),
                    total_pages=sum(d.pages for d in lvl_docs),
                    areas=areas,
                )
            )
        return result

    def list_documents(
        self,
        level: Optional[int] = None,
        area: Optional[str] = None,
        query: Optional[str] = None,
        rag_only: bool = False,
        only_available: bool = False,
    ) -> LibraryCatalogResponseDTO:
        filtered = list(self._docs_cache)

        if level is not None:
            filtered = [d for d in filtered if d.level == level]
        if area:
            area_norm = _normalize(area)
            filtered = [d for d in filtered if _normalize(d.area) == area_norm]
        if rag_only:
            filtered = [d for d in filtered if d.rag_indexed]
        if only_available:
            filtered = [d for d in filtered if d.available_on_disk]
        if query and query.strip():
            tokens = [t for t in _normalize(query).split() if len(t) >= 2]
            if tokens:
                def _matches(doc: LibraryDocumentDTO) -> bool:
                    haystack = _normalize(
                        " ".join(
                            [
                                doc.title,
                                doc.subtitle,
                                doc.area,
                                doc.level_name,
                                doc.semester_range,
                                doc.filename,
                                " ".join(doc.cie10_codes),
                                " ".join(doc.competencies),
                            ]
                        )
                    )
                    return all(tok in haystack for tok in tokens)

                filtered = [d for d in filtered if _matches(d)]

        all_areas = sorted({d.area for d in self._docs_cache})
        raw = self._catalog_raw or {}
        return LibraryCatalogResponseDTO(
            schema_version=str(raw.get("schema_version", "1.0.0")),
            country=str(raw.get("country", "Ecuador")),
            issuer_authority=str(
                raw.get("issuer_authority", "Ministerio de Salud Pública del Ecuador (MSP)")
            ),
            total_documents=len(filtered),
            total_pages=sum(d.pages for d in filtered),
            available_areas=all_areas,
            levels=self.list_levels(),
            documents=filtered,
        )

    def get_document(self, doc_id: str) -> Optional[LibraryDocumentDTO]:
        return self._docs_by_id.get(doc_id)

    def _resolve_doc_from_source(self, source_name: str) -> Optional[LibraryDocumentDTO]:
        if not source_name:
            return None
        key = _stem_key(source_name)
        if key in self._docs_by_stem:
            return self._docs_by_stem[key]
        for stem, doc in self._docs_by_stem.items():
            if key and (key in stem or stem in key):
                return doc
        return None

    def _ensure_non_rag_pages_index(self) -> List[Dict[str, Any]]:
        """Indexa de forma perezosa (en memoria) las páginas de documentos oficiales no incluidos en ChromaDB v3."""
        if self._non_rag_pages_cache is not None:
            return self._non_rag_pages_cache

        import pymupdf

        pages_index: List[Dict[str, Any]] = []
        for doc in self._docs_cache:
            if doc.rag_indexed or not doc.available_on_disk:
                continue
            pdf_path = self._raw_pdfs_root / doc.relative_path
            if not pdf_path.is_file():
                continue
            try:
                with pymupdf.open(pdf_path) as pdf:
                    for page_idx in range(len(pdf)):
                        raw_txt = pdf[page_idx].get_text("text") or ""
                        clean_txt = re.sub(r"\s+", " ", raw_txt).strip()
                        if len(clean_txt) < 60:
                            continue
                        pages_index.append(
                            {
                                "doc": doc,
                                "page": page_idx + 1,
                                "text": clean_txt,
                                "norm": _normalize(clean_txt),
                            }
                        )
            except Exception as err:
                logger.warning(f"No se pudo indexar texto de {doc.filename}: {err}")

        self._non_rag_pages_cache = pages_index
        return pages_index

    def _search_non_rag_documents(
        self,
        query: str,
        level: Optional[int],
        limit: int = 4,
    ) -> List[LibrarySemanticHitDTO]:
        tokens = [t for t in _normalize(query).split() if len(t) >= 3]
        if not tokens:
            return []

        scored: List[tuple[float, Dict[str, Any]]] = []
        for entry in self._ensure_non_rag_pages_index():
            doc: LibraryDocumentDTO = entry["doc"]
            if level is not None and doc.level != level:
                continue
            norm_txt: str = entry["norm"]
            matched_tokens = sum(1 for t in tokens if t in norm_txt)
            if matched_tokens == 0:
                continue
            coverage = matched_tokens / len(tokens)
            # Requerir coincidencia sustantiva (>=50% de términos clave)
            if coverage < 0.5:
                continue
            tf_bonus = sum(min(norm_txt.count(t), 5) for t in tokens) * 0.002
            score = round(0.015 * coverage + tf_bonus, 5)
            scored.append((score, entry))

        scored.sort(key=lambda pair: pair[0], reverse=True)
        hits: List[LibrarySemanticHitDTO] = []
        seen_doc_pages: set[tuple[str, int]] = set()
        for score, entry in scored:
            doc = entry["doc"]
            page_num = int(entry["page"])
            key = (doc.id, page_num)
            if key in seen_doc_pages:
                continue
            seen_doc_pages.add(key)

            raw_text: str = entry["text"]
            # Centrar snippet alrededor de la primera coincidencia del término más largo
            anchor = max(tokens, key=len)
            pos = entry["norm"].find(anchor)
            start = max(0, pos - 120) if pos >= 0 else 0
            snippet = raw_text[start : start + 420].strip()

            hits.append(
                LibrarySemanticHitDTO(
                    chunk_id=f"pdf_{doc.id}_p{page_num}",
                    document_id=doc.id,
                    document_title=doc.title,
                    filename=doc.filename,
                    level=doc.level,
                    level_name=doc.level_name,
                    semester_range=doc.semester_range,
                    area=doc.area,
                    page=page_num,
                    score=score,
                    snippet=snippet,
                    pdf_url=doc.pdf_url,
                    pdf_page_url=f"{doc.pdf_url}#page={page_num}",
                )
            )
            if len(hits) >= limit:
                break
        return hits

    def semantic_search(
        self,
        query: str,
        level: Optional[int] = None,
        top_k: int = 8,
    ) -> LibrarySearchResponseDTO:
        from rag.retriever import retrieve_top_k_chunks

        fetch_k = max(top_k * 3, 18) if level is not None else max(top_k, 8)
        raw_chunks = retrieve_top_k_chunks(query=query, top_k=fetch_k, retrieval_mode="hybrid")

        hits: List[LibrarySemanticHitDTO] = []
        for idx, ch in enumerate(raw_chunks):
            if not isinstance(ch, dict):
                continue
            source_raw = str(
                ch.get("gpc_id")
                or ch.get("guia_fuente")
                or ""
            )
            matched_doc = self._resolve_doc_from_source(source_raw)
            if not matched_doc and ch.get("guia_fuente"):
                matched_doc = self._resolve_doc_from_source(str(ch.get("guia_fuente")))

            if level is not None:
                if matched_doc is None or matched_doc.level != level:
                    continue

            page_val = ch.get("pagina_pdf") or ch.get("pagina") or 1
            try:
                page_num = max(1, int(page_val))
            except (TypeError, ValueError):
                page_num = 1

            raw_text = str(ch.get("texto") or "").strip()
            snippet = re.sub(r"\s+", " ", raw_text)[:420]
            score_val = float(ch.get("rrf_score") or 0.0)
            chunk_id = str(ch.get("chunk_id") or f"hit_{idx}")

            pdf_url = matched_doc.pdf_url if matched_doc else None
            pdf_page_url = f"{pdf_url}#page={page_num}" if pdf_url else None

            hits.append(
                LibrarySemanticHitDTO(
                    chunk_id=chunk_id,
                    document_id=matched_doc.id if matched_doc else None,
                    document_title=(
                        matched_doc.title
                        if matched_doc
                        else (str(ch.get("guia_fuente") or "") or "Guía de Práctica Clínica (GPC Ecuador)")
                    ),
                    filename=matched_doc.filename if matched_doc else os.path.basename(source_raw),
                    level=matched_doc.level if matched_doc else None,
                    level_name=matched_doc.level_name if matched_doc else None,
                    semester_range=matched_doc.semester_range if matched_doc else None,
                    area=matched_doc.area if matched_doc else None,
                    page=page_num,
                    score=round(score_val, 5),
                    snippet=snippet,
                    pdf_url=pdf_url,
                    pdf_page_url=pdf_page_url,
                )
            )
            if len(hits) >= top_k:
                break

        # TODO(v4-a100): Una vez ejecutado colab_v4_a100_train_and_publish.ipynb + scripts/finalize_v4_release.py,
        # los 51/51 documentos estarán vectorizados en gpc_msp_v4 y _search_non_rag_documents retornará vacío automáticamente.
        extra_hits = self._search_non_rag_documents(
            query=query,
            level=level,
            limit=max(3, top_k - len(hits)) if len(hits) < top_k else 2,
        )
        if extra_hits:
            combined = hits + extra_hits
            combined.sort(key=lambda h: h.score, reverse=True)
            hits = combined[:top_k]

        from core.config import CHROMA_COLLECTION_NAME
        active_ver = "v4" if CHROMA_COLLECTION_NAME == "gpc_msp_v4" else "v3"
        return LibrarySearchResponseDTO(
            query=query,
            engine=f"Ateneo-BGE-M3 {active_ver} + BM25 + RRF ({CHROMA_COLLECTION_NAME})",
            level_filter=level,
            total_hits=len(hits),
            hits=hits,
        )


_library_service_singleton: Optional[LibraryService] = None


def get_library_service() -> LibraryService:
    global _library_service_singleton
    if _library_service_singleton is None:
        _library_service_singleton = LibraryService()
    return _library_service_singleton
