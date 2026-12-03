#!/usr/bin/env python3
"""
Ateneo+ — Generador Científico de Dataset de Recuperación Clínica v4 (51 documentos / 9,082 chunks).

Amplía el dataset verificado v3 (1,987 tripletas sobre 44 GPCs) preservando su split exacto
e incorporando ~450 tripletas clínicas/normativas nuevas sobre los 8 documentos oficiales
de Ciclo Básico, Preclínico, Inmunizaciones (ENI), Consentimiento Informado, AIEPI 2026 y CNMB 2026.

Produce:
  - backend/data/datasets/retrieval_train_v4.json
  - backend/data/datasets/retrieval_val_v4.json
  - backend/data/datasets/retrieval_test_blind_v4.json
  - backend/data/datasets/checksums_v4.sha256
"""

from __future__ import annotations

import concurrent.futures
import hashlib
import json
import os
import random
import re
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "backend"))

from dotenv import load_dotenv
from google import genai
from google.genai import types
from rank_bm25 import BM25Okapi

from rag.retriever import is_paratext_or_index_chunk, tokenize_medical_text

load_dotenv(ROOT_DIR / ".env", override=False)

CORPUS_PATH = ROOT_DIR / "backend" / "data" / "extracted" / "chunks_corpus_v3.json"
DATASETS_DIR = ROOT_DIR / "backend" / "data" / "datasets"
TARGET_NEW_SAMPLES = 480
BATCH_SIZE = 10
MAX_WORKERS = 6
SEED = 42
MODEL_NAME = os.getenv("DATASET_GEN_MODEL", "gemini-flash-lite-latest")

NORMATIVE_SIGNAL_RE = re.compile(
    r"\b(recomienda|tratamiento|dosis|mg|mcg|ml|diagn[oó]stico|criterios|manejo|f[aá]rmaco|"
    r"vacuna|inmuniz|esquema|consentimiento|paciente|bioseguridad|ni[nñ]ez|salud\s+mental|"
    r"medicamento|cnmb|aiepi|signos\s+de\s+peligro|profilaxis|seguimiento|contraindic|"
    r"hospitaliz|referencia|tamizaje|protocolo|obligatorio|procedimiento|atenci[oó]n)\b",
    re.IGNORECASE,
)


def is_high_value_new_chunk(chunk: Dict[str, Any]) -> bool:
    txt = (chunk.get("texto") or "").strip()
    sec = (chunk.get("seccion") or "").strip()
    if len(txt) < 260:
        return False
    if is_paratext_or_index_chunk(txt, sec):
        return False
    if len(NORMATIVE_SIGNAL_RE.findall(txt)) < 2:
        return False
    return True


def generate_queries_batch(
    client: genai.Client,
    batch: List[Dict[str, Any]],
    batch_idx: int,
) -> Dict[str, str]:
    items_prompt = []
    for c in batch:
        snippet = (c.get("texto") or "").strip()[:950]
        items_prompt.append(
            f"ID: {c['chunk_id']}\n"
            f"DOCUMENTO: {c.get('guia_titulo', c.get('guia_archivo'))}\n"
            f"TEXTO:\n{snippet}\n---"
        )

    prompt = (
        "Eres un médico docente universitario de Ecuador experto en normativa del MSP y Guías de Práctica Clínica.\n"
        "Para cada fragmento proporcionado, redacta UNA sola pregunta clínica o normativa específica en español "
        "(15 a 35 palabras) cuya respuesta se encuentre DIRECTAMENTE en ese fragmento.\n"
        "REGLAS ESTRICTAS:\n"
        "- Cada pregunta debe ser única y específica al contenido concreto (dosis, vacunas, bioética, criterios AIEPI, CNMB, procedimientos).\n"
        "- Prohibido usar plantillas repetitivas o mencionar 'este fragmento', 'esta tabla' o 'página'.\n"
        "- No incluyas la respuesta completa dentro de la pregunta.\n"
        "- Responde EXCLUSIVAMENTE un objeto JSON válido con formato: {\"<chunk_id>\": \"<pregunta>\", ...}.\n\n"
        + "\n".join(items_prompt)
    )

    for attempt in range(3):
        try:
            resp = client.models.generate_content(
                model=MODEL_NAME,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0.35,
                    response_mime_type="application/json",
                ),
            )
            raw = (resp.text or "").strip()
            if raw.startswith("```"):
                raw = re.sub(r"^```[a-zA-Z]*\n?", "", raw)
                raw = re.sub(r"\n?```$", "", raw).strip()
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                return {
                    str(k): str(v).strip()
                    for k, v in parsed.items()
                    if isinstance(v, str) and len(v.strip()) >= 20
                }
        except Exception as err:
            if attempt == 2:
                print(f"[WARN] Batch {batch_idx} falló tras 3 intentos: {err}", flush=True)
            else:
                time.sleep(1.5 * (attempt + 1))
    return {}


def main() -> None:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY no configurada en .env")

    # 1. Cargar splits v3 existentes (preservando trazabilidad científica)
    train_v3 = json.load(open(DATASETS_DIR / "retrieval_train_v3.json", encoding="utf-8"))
    val_v3 = json.load(open(DATASETS_DIR / "retrieval_val_v3.json", encoding="utf-8"))
    test_v3 = json.load(open(DATASETS_DIR / "retrieval_test_blind_v3.json", encoding="utf-8"))
    print(f"[INFO] Base v3 cargada: train={len(train_v3)}, val={len(val_v3)}, test={len(test_v3)}")

    seen_queries = {
        re.sub(r"\s+", " ", (t.get("query") or "").strip().lower())
        for t in (train_v3 + val_v3 + test_v3)
    }

    # 2. Cargar corpus ampliado (9,082 chunks) y seleccionar chunks de los 8 documentos nuevos
    corpus: List[Dict[str, Any]] = json.load(open(CORPUS_PATH, encoding="utf-8"))
    new_docs_chunks: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for c in corpus:
        if c.get("eje_clinico") == "00_fundamentos_preclinico" and is_high_value_new_chunk(c):
            new_docs_chunks[c["guia_archivo"]].append(c)

    print(
        f"[INFO] Chunks nuevos de alto valor disponibles: "
        f"{sum(len(v) for v in new_docs_chunks.values())} en {len(new_docs_chunks)} documentos."
    )

    rng = random.Random(SEED)
    selected: List[Dict[str, Any]] = []
    leftovers: List[Dict[str, Any]] = []
    per_doc_quota = max(35, TARGET_NEW_SAMPLES // max(1, len(new_docs_chunks)))

    for doc_name in sorted(new_docs_chunks.keys()):
        pool = list(new_docs_chunks[doc_name])
        rng.shuffle(pool)
        take = min(len(pool), per_doc_quota)
        selected.extend(pool[:take])
        leftovers.extend(pool[take:])
        print(f"  -> {doc_name}: {take} chunks seleccionados (pool={len(pool)})")

    if len(selected) < TARGET_NEW_SAMPLES and leftovers:
        rng.shuffle(leftovers)
        selected.extend(leftovers[: TARGET_NEW_SAMPLES - len(selected)])
    rng.shuffle(selected)

    # 3. Construir BM25 sobre los 9,082 chunks para minar Hard Negatives reales
    print("[INFO] Construyendo BM25 sobre 9,082 chunks para Hard Negatives...", flush=True)
    tokenized_corpus = [tokenize_medical_text(c.get("texto", "")) for c in corpus]
    bm25 = BM25Okapi(tokenized_corpus)

    # 4. Generar preguntas clínicas/normativas en paralelo
    client = genai.Client(api_key=api_key)
    batches = [selected[i : i + BATCH_SIZE] for i in range(0, len(selected), BATCH_SIZE)]
    print(f"[INFO] Generando queries ({len(batches)} lotes con {MODEL_NAME})...", flush=True)

    chunk_queries: Dict[str, str] = {}
    t0 = time.time()
    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
        futures = {ex.submit(generate_queries_batch, client, b, idx): idx for idx, b in enumerate(batches)}
        done = 0
        for fut in concurrent.futures.as_completed(futures):
            chunk_queries.update(fut.result())
            done += 1
            if done % 10 == 0 or done == len(batches):
                print(f"  -> Lotes: {done}/{len(batches)} | Queries válidas: {len(chunk_queries)} ({time.time()-t0:.1f}s)", flush=True)

    # 5. Minar Hard Negatives intra-guía / intra-eje y deduplicar queries
    new_triplets: List[Dict[str, Any]] = []
    for c in selected:
        cid = c["chunk_id"]
        q = chunk_queries.get(cid, "").strip()
        if not q or len(q) < 25:
            continue
        q_norm = re.sub(r"\s+", " ", q.lower())
        if q_norm in seen_queries:
            continue
        seen_queries.add(q_norm)

        scores = bm25.get_scores(tokenize_medical_text(q))
        top_candidates = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:40]

        pos_doc = c["guia_archivo"]
        pos_eje = c["eje_clinico"]
        pos_page = str(c.get("pagina_pdf", ""))
        neg_chunk: Optional[Dict[str, Any]] = None
        neg_type = "Hard Negative Intra-Guia"

        for cand_i in top_candidates:
            cand = corpus[cand_i]
            if cand["chunk_id"] == cid:
                continue
            if cand["guia_archivo"] == pos_doc and str(cand.get("pagina_pdf", "")) != pos_page and len(cand.get("texto", "")) >= 180:
                neg_chunk = cand
                neg_type = "Hard Negative Intra-Guia"
                break

        if neg_chunk is None:
            for cand_i in top_candidates:
                cand = corpus[cand_i]
                if cand["chunk_id"] == cid:
                    continue
                if cand["eje_clinico"] == pos_eje and len(cand.get("texto", "")) >= 180:
                    neg_chunk = cand
                    neg_type = "Hard Negative Intra-Eje"
                    break

        if neg_chunk is None:
            cand = corpus[rng.randrange(len(corpus))]
            if cand["chunk_id"] == cid:
                continue
            neg_chunk = cand
            neg_type = "Negative Aleatorio"

        new_triplets.append(
            {
                "id": f"triplet_v4_new_{len(new_triplets)+1:05d}",
                "chunk_id": cid,
                "neg_chunk_id": neg_chunk["chunk_id"],
                "query": q,
                "pos": c["texto"].strip(),
                "neg": neg_chunk["texto"].strip(),
                "guia_fuente": pos_doc,
                "guia_titulo": c.get("guia_titulo", ""),
                "seccion": c.get("seccion", ""),
                "pagina_pdf": c.get("pagina_pdf", ""),
                "cie10": c.get("cie10", ""),
                "cie11": c.get("cie11", ""),
                "eje_clinico": pos_eje,
                "tipo_negativo": neg_type,
            }
        )

    print(f"[INFO] Tripletas nuevas construidas: {len(new_triplets)} (0% duplicadas)", flush=True)

    # 6. Split estratificado 70/15/15 por documento para las nuevas tripletas y fusión con v3
    by_doc: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for t in new_triplets:
        by_doc[t["guia_fuente"]].append(t)

    add_train, add_val, add_test = [], [], []
    for doc_name, items in sorted(by_doc.items()):
        rng.shuffle(items)
        n = len(items)
        n_train = int(n * 0.70)
        n_val = int(n * 0.15)
        add_train.extend(items[:n_train])
        add_val.extend(items[n_train : n_train + n_val])
        add_test.extend(items[n_train + n_val :])

    train_v4 = list(train_v3) + add_train
    val_v4 = list(val_v3) + add_val
    test_v4 = list(test_v3) + add_test
    rng.shuffle(train_v4)
    rng.shuffle(val_v4)
    rng.shuffle(test_v4)

    outputs = {
        "retrieval_train_v4.json": train_v4,
        "retrieval_val_v4.json": val_v4,
        "retrieval_test_blind_v4.json": test_v4,
    }
    checksum_lines = []
    for fname, payload in outputs.items():
        fpath = DATASETS_DIR / fname
        raw_bytes = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        fpath.write_bytes(raw_bytes)
        sha = hashlib.sha256(raw_bytes).hexdigest()
        checksum_lines.append(f"{sha}  {fname}")
        print(f"  [SAVED] {fname}: {len(payload)} tripletas | sha256={sha[:16]}...", flush=True)

    (DATASETS_DIR / "checksums_v4.sha256").write_text("\n".join(checksum_lines) + "\n", encoding="utf-8")
    total_v4 = len(train_v4) + len(val_v4) + len(test_v4)
    print(f"[DONE] Dataset v4 generado con éxito: {total_v4} tripletas únicas (51 documentos MSP Ecuador).", flush=True)


if __name__ == "__main__":
    main()
