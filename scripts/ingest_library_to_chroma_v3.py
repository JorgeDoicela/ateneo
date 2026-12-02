"""
Ingesta incremental determinista de los documentos de la Biblioteca Clínica Curricular
al corpus unificado v3 (chunks_corpus_v3.json + bm25_index_v3.pkl + ChromaDB gpc_msp_v3).

Mantiene intactos los 6,895 chunks y embeddings ya calculados en NVIDIA A100-SXM4-80GB
e incorpora los documentos oficiales faltantes (Ciclo Básico, Inmunizaciones ENI, AIEPI,
CNMB, Consentimiento Informado, Atención Integral a la Niñez, Salud Mental, Bioseguridad)
usando el mismo encoder fine-tuned `ateneo-bge-m3-ecuador-v3`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import pickle
import re
import sqlite3
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Set

import pymupdf

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
CATALOG_PATH = BACKEND_DIR / "data" / "library_catalog.json"
RAW_PDFS_DIR = BACKEND_DIR / "data" / "raw_pdfs"
CORPUS_PATH = BACKEND_DIR / "data" / "extracted" / "chunks_corpus_v3.json"
BM25_PATH = BACKEND_DIR / "data" / "extracted" / "bm25_index_v3.pkl"
CHROMA_DIR = BACKEND_DIR / "data" / "chroma_db_v3"
MODEL_DIR = BACKEND_DIR / "data" / "models" / "ateneo-bge-m3-ecuador-v3"
COLLECTION_NAME = "gpc_msp_v3"

SPANISH_STOPWORDS = {
    "de", "la", "que", "el", "en", "y", "a", "los", "del", "se", "las", "por",
    "un", "para", "con", "no", "una", "su", "al", "lo", "como", "mas", "pero",
    "sus", "le", "ya", "o", "este", "si", "porque", "esta", "entre", "cuando",
    "muy", "sin", "sobre", "tambien", "me", "hasta", "hay", "donde", "quien",
    "desde", "todo", "nos", "durante", "todos", "uno", "les", "ni", "contra",
    "otros", "ese", "eso", "ante", "ellos", "e", "esto", "mi", "antes", "algunos",
}


def tokenize_bm25(text: str) -> List[str]:
    tokens = re.findall(r"[a-zA-ZáéíóúñÁÉÍÓÚÑ0-9]+", (text or "").lower())
    return [t for t in tokens if len(t) > 1 and t not in SPANISH_STOPWORDS]


def chunk_pdf_document(doc_meta: Dict[str, Any], seen_hashes: Set[str]) -> List[Dict[str, Any]]:
    pdf_path = RAW_PDFS_DIR / doc_meta["relative_path"]
    if not pdf_path.is_file():
        raise FileNotFoundError(f"PDF no encontrado: {pdf_path}")

    stem = Path(doc_meta["filename"]).stem
    clean_stem = re.sub(r"[^a-zA-Z0-9_-]+", "_", stem)[:48]
    cie10_str = ", ".join(doc_meta.get("cie10_codes") or [])
    area = doc_meta.get("area", "Salud Pública y Bioética")
    year = int(doc_meta.get("year", 2024))

    chunks: List[Dict[str, Any]] = []
    chunk_counter = 0

    with pymupdf.open(pdf_path) as pdf:
        for page_idx in range(len(pdf)):
            raw_text = pdf[page_idx].get_text("text") or ""
            # Limpieza de espacios conservando saltos de párrafo
            lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in raw_text.splitlines()]
            cleaned = "\n".join(ln for ln in lines if ln)
            if len(cleaned) < 120:
                continue

            # Segmentar páginas largas en ventanas de ~1,400 chars con solapamiento de 200 chars
            window = 1400
            overlap = 200
            start = 0
            while start < len(cleaned):
                end = min(len(cleaned), start + window)
                if end < len(cleaned):
                    # Cortar en límite de oración o salto de línea si es posible
                    cut = max(cleaned.rfind("\n", start + 700, end), cleaned.rfind(". ", start + 700, end))
                    if cut > start + 500:
                        end = cut + 1
                piece = cleaned[start:end].strip()
                if len(piece) >= 100:
                    h = hashlib.sha256(piece.encode("utf-8")).hexdigest()
                    if h not in seen_hashes:
                        seen_hashes.add(h)
                        chunk_counter += 1
                        chunks.append(
                            {
                                "chunk_id": f"msp_{clean_stem}_chunk_{chunk_counter:04d}",
                                "guia_archivo": doc_meta["filename"],
                                "guia_titulo": doc_meta["title"],
                                "eje_clinico": "00_fundamentos_preclinico",
                                "eje_nombre": f"Nivel {doc_meta['level']} - {area}",
                                "cie10": cie10_str,
                                "cie11": "",
                                "acuerdo_ministerial": f"Normativa MSP Ecuador ({year})",
                                "anio": year,
                                "pagina_pdf": page_idx + 1,
                                "pagina_impresa_real": str(page_idx + 1),
                                "seccion": doc_meta["title"],
                                "tipo_contenido": "texto",
                                "texto": piece,
                                "num_tokens": len(piece.split()),
                                "num_caracteres": len(piece),
                                "sha256": h,
                            }
                        )
                if end >= len(cleaned):
                    break
                start = max(end - overlap, start + 1)

    return chunks


def extract_and_update_corpus() -> List[Dict[str, Any]]:
    with open(CATALOG_PATH, "r", encoding="utf-8") as f:
        catalog = json.load(f)
    with open(CORPUS_PATH, "r", encoding="utf-8") as f:
        corpus: List[Dict[str, Any]] = json.load(f)

    existing_files = {c.get("guia_archivo", "").lower() for c in corpus}
    seen_hashes = {c.get("sha256", "") for c in corpus if c.get("sha256")}

    new_chunks: List[Dict[str, Any]] = []
    added_docs = 0
    for doc_meta in catalog["documents"]:
        fname = doc_meta["filename"]
        if fname.lower() in existing_files:
            continue
        doc_chunks = chunk_pdf_document(doc_meta, seen_hashes)
        if doc_chunks:
            new_chunks.extend(doc_chunks)
            added_docs += 1
            print(f"  [+] {fname}: +{len(doc_chunks)} chunks")

    if new_chunks:
        corpus.extend(new_chunks)
        with open(CORPUS_PATH, "w", encoding="utf-8") as f:
            json.dump(corpus, f, indent=2, ensure_ascii=False)
        print(f"[OK] Corpus v3 actualizado: {len(corpus)} chunks totales (+{len(new_chunks)} de {added_docs} docs)")
    else:
        print(f"[OK] Corpus v3 ya contenía todos los documentos ({len(corpus)} chunks).")

    # Reconstruir índice BM25 v3 en formato canónico {"bm25": ..., "chunk_ids": ...}
    from rank_bm25 import BM25Okapi

    tokenized = [tokenize_bm25(c.get("texto", "")) for c in corpus]
    bm25 = BM25Okapi(tokenized)
    chunk_ids = [c["chunk_id"] for c in corpus]
    with open(BM25_PATH, "wb") as f:
        pickle.dump({"bm25": bm25, "chunk_ids": chunk_ids}, f)
    print(f"[OK] BM25 v3 reconstruido: {len(chunk_ids)} chunks ({BM25_PATH.stat().st_size / 1024 / 1024:.2f} MB)")

    return corpus


def upsert_missing_into_chroma(corpus: List[Dict[str, Any]], batch_size: int = 64) -> int:
    os.environ["ANONYMIZED_TELEMETRY"] = "False"
    os.environ["CHROMA_TELEMETRY"] = "False"

    import chromadb
    from sentence_transformers import SentenceTransformer

    client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    collection = client.get_or_create_collection(name=COLLECTION_NAME)
    existing_ids = set(collection.get(include=[])["ids"])
    missing = [c for c in corpus if c["chunk_id"] not in existing_ids]

    print(f"[ChromaDB v3] Existentes: {len(existing_ids)} | Faltantes por vectorizar: {len(missing)}")
    if not missing:
        return len(existing_ids)

    model_src = str(MODEL_DIR) if MODEL_DIR.exists() else "doiceladev/ateneo-bge-m3-ecuador-v3"
    print(f"[Encoder] Cargando {model_src}...")
    t0 = time.time()
    model = SentenceTransformer(model_src)
    print(f"[Encoder] Cargado en {time.time() - t0:.1f}s (device={model.device})")

    t_enc = time.time()
    for start in range(0, len(missing), batch_size):
        batch = missing[start : start + batch_size]
        texts = [c["texto"] for c in batch]
        ids = [c["chunk_id"] for c in batch]
        metadatas = [
            {
                "gpc_id": str(c.get("guia_archivo", "")),
                "guia_fuente": str(c.get("guia_titulo", "")),
                "gpc_titulo": str(c.get("guia_titulo", "")),
                "eje_clinico": str(c.get("eje_clinico", "")),
                "cie10": str(c.get("cie10", "")),
                "cie11": str(c.get("cie11", "")),
                "anio": int(c.get("anio", 2019)),
                "pagina_pdf": int(c.get("pagina_pdf", 1)),
                "pagina_impresa_real": str(c.get("pagina_impresa_real", "ND")),
                "seccion": str(c.get("seccion", "General"))[:200],
            }
            for c in batch
        ]
        embeddings = model.encode(texts, batch_size=min(32, batch_size), normalize_embeddings=True).tolist()
        collection.upsert(ids=ids, documents=texts, embeddings=embeddings, metadatas=metadatas)
        done = min(start + batch_size, len(missing))
        if done % 256 == 0 or done == len(missing):
            print(f"  [Upsert] {done}/{len(missing)} chunks vectorizados ({time.time() - t_enc:.1f}s)")

    total = collection.count()
    # Verificar integridad SQLite
    sqlite_path = CHROMA_DIR / "chroma.sqlite3"
    if sqlite_path.exists():
        con = sqlite3.connect(str(sqlite_path))
        chk = con.execute("PRAGMA integrity_check;").fetchone()[0]
        con.close()
        print(f"[SQLite] PRAGMA integrity_check = {chk}")
        if chk != "ok":
            raise RuntimeError(f"SQLite integrity_check falló: {chk}")

    print(f"[OK] ChromaDB v3 ({COLLECTION_NAME}) actualizada: {total} embeddings totales.")
    return total


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--extract-only", action="store_true")
    parser.add_argument("--batch-size", type=int, default=64)
    args = parser.parse_args()

    corpus = extract_and_update_corpus()
    if not args.extract_only:
        upsert_missing_into_chroma(corpus, batch_size=args.batch_size)


if __name__ == "__main__":
    main()
