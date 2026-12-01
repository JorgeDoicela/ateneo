#!/usr/bin/env python3
"""
Ateneo+ — Generador Científico de Dataset de Recuperación Clínica v3.
Construye tripletas (query, pos, neg) de alta fidelidad sobre las 44 GPCs oficiales
del MSP Ecuador (chunks_corpus_v3.json):
  1. Filtra estrictamente paratexto, índices, abreviaturas y bibliografía.
  2. Muestrea estratificadamente ~2,000 chunks clínicos sustantivos cubriendo las 44 GPCs.
  3. Genera preguntas clínicas específicas al contenido exacto de cada chunk mediante LLM
     (garantizando 0% de queries duplicadas y alta especificidad clínica).
  4. Mina Hard Negatives reales (intra-guía / intra-eje) con BM25Okapi.
  5. Divide estratificadamente en train (70%) / val (15%) / test_blind (15%) con seed=42
     y genera checksums SHA-256.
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
from typing import Any, Dict, List, Optional, Tuple

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "backend"))

from dotenv import load_dotenv
from google import genai
from google.genai import types
from rank_bm25 import BM25Okapi

from rag.retriever import is_paratext_or_index_chunk, tokenize_medical_text

load_dotenv(ROOT_DIR / ".env", override=False)

CORPUS_V3_PATH = ROOT_DIR / "backend" / "data" / "extracted" / "chunks_corpus_v3.json"
DATASETS_DIR = ROOT_DIR / "backend" / "data" / "datasets"
TARGET_SAMPLES = 2000
BATCH_SIZE = 10
MAX_WORKERS = 6
SEED = 42
MODEL_NAME = os.getenv("DATASET_GEN_MODEL", "gemini-flash-lite-latest")


CLINICAL_SIGNAL_RE = re.compile(
    r"\b(recomienda|tratamiento|dosis|mg|mcg|ml|diagn[oó]stico|criterios|manejo|f[aá]rmaco|"
    r"antib[ií][oó]tico|signos\s+de\s+alarma|severidad|contraindic|profilaxis|seguimiento|"
    r"esquema|primera\s+l[ií]nea|hospitaliz|referencia|tamizaje|glucemia|hemoglobina|presi[oó]n)\b",
    re.IGNORECASE,
)


def is_high_value_clinical_chunk(chunk: Dict[str, Any]) -> bool:
    txt = (chunk.get("texto") or "").strip()
    sec = (chunk.get("seccion") or "").strip()
    if len(txt) < 280:
        return False
    if is_paratext_or_index_chunk(txt, sec):
        return False
    low_sec = sec.lower()
    if any(bad in low_sec for bad in ("glosario", "bibliograf", "referencias", "acronimo", "siglas", "presentaci", "introducci", "metodolog")):
        return False
    if len(CLINICAL_SIGNAL_RE.findall(txt)) < 2:
        return False
    return True


def stratified_sample_chunks(corpus: List[Dict[str, Any]], target: int, seed: int = 42) -> List[Dict[str, Any]]:
    rng = random.Random(seed)
    by_doc: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for c in corpus:
        if is_high_value_clinical_chunk(c):
            by_doc[c["guia_archivo"]].append(c)

    print(f"[INFO] Chunks clínicos de alto valor disponibles: {sum(len(v) for v in by_doc.values())} en {len(by_doc)} GPCs.")

    selected: List[Dict[str, Any]] = []
    # Garantizar cobertura mínima por cada GPC (hasta 30 por guía primero, luego proporcional)
    docs = sorted(by_doc.keys())
    per_doc_quota = max(15, target // max(1, len(docs)))
    leftovers: List[Dict[str, Any]] = []

    for d in docs:
        pool = list(by_doc[d])
        rng.shuffle(pool)
        take = min(len(pool), per_doc_quota)
        selected.extend(pool[:take])
        leftovers.extend(pool[take:])

    if len(selected) < target and leftovers:
        rng.shuffle(leftovers)
        selected.extend(leftovers[: target - len(selected)])
    elif len(selected) > target:
        rng.shuffle(selected)
        selected = selected[:target]

    rng.shuffle(selected)
    print(f"[INFO] Seleccionados estratificadamente: {len(selected)} chunks.")
    return selected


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
            f"GUIA: {c.get('guia_titulo', c.get('guia_archivo'))}\n"
            f"TEXTO:\n{snippet}\n---"
        )

    prompt = (
        "Eres un médico docente especialista en Guías de Práctica Clínica de Ecuador.\n"
        "Para cada fragmento proporcionado, redacta UNA sola pregunta clínica específica en español "
        "(15 a 35 palabras) cuya respuesta se encuentre DIRECTAMENTE en los datos clínicos, dosis, "
        "criterios, fármacos o algoritmos de ese fragmento.\n"
        "REGLAS ESTRICTAS:\n"
        "- Cada pregunta debe ser única y específica al contenido concreto del fragmento.\n"
        "- Prohibido usar plantillas genéricas repetitivas o mencionar 'este fragmento', 'esta tabla' o 'página'.\n"
        "- No incluyas la respuesta completa dentro de la pregunta.\n"
        "- Responde EXCLUSIVAMENTE un objeto JSON válido con formato: {\"<chunk_id>\": \"<pregunta clínica>\", ...}.\n\n"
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
                return {str(k): str(v).strip() for k, v in parsed.items() if isinstance(v, str) and len(v.strip()) >= 20}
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

    corpus: List[Dict[str, Any]] = json.load(open(CORPUS_V3_PATH, encoding="utf-8"))
    selected = stratified_sample_chunks(corpus, TARGET_SAMPLES, seed=SEED)

    # 1. Construir índice BM25 sobre todo el corpus v3 para minar Hard Negatives reales
    print("[INFO] Construyendo índice BM25 para minería de Hard Negatives...", flush=True)
    tokenized_corpus = [tokenize_medical_text(c.get("texto", "")) for c in corpus]
    bm25 = BM25Okapi(tokenized_corpus)
    cid_to_idx = {c["chunk_id"]: i for i, c in enumerate(corpus)}

    # 2. Generar queries clínicas específicas en paralelo por lotes
    client = genai.Client(api_key=api_key)
    batches = [selected[i : i + BATCH_SIZE] for i in range(0, len(selected), BATCH_SIZE)]
    print(f"[INFO] Generando queries clínicas específicas ({len(batches)} lotes con {MODEL_NAME})...", flush=True)

    chunk_queries: Dict[str, str] = {}
    t0 = time.time()
    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
        futures = {ex.submit(generate_queries_batch, client, b, idx): idx for idx, b in enumerate(batches)}
        done_count = 0
        for fut in concurrent.futures.as_completed(futures):
            res = fut.result()
            chunk_queries.update(res)
            done_count += 1
            if done_count % 25 == 0 or done_count == len(batches):
                print(f"  -> Progreso lotes: {done_count}/{len(batches)} | Queries válidas: {len(chunk_queries)} ({time.time()-t0:.1f}s)", flush=True)

    # 3. Construir tripletas deduplicadas por query y minar Hard Negatives intra-guía / intra-eje
    seen_queries = set()
    triplets: List[Dict[str, Any]] = []
    rng = random.Random(SEED)

    for c in selected:
        cid = c["chunk_id"]
        q = chunk_queries.get(cid, "").strip()
        if not q or len(q) < 25:
            continue
        q_norm = re.sub(r"\s+", " ", q.lower())
        if q_norm in seen_queries:
            continue
        seen_queries.add(q_norm)

        # Minar Hard Negative con BM25: alto score léxico, distinto chunk_id, preferiblemente misma guía o mismo eje
        q_tokens = tokenize_medical_text(q)
        scores = bm25.get_scores(q_tokens)
        top_candidates = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:40]

        pos_doc = c["guia_archivo"]
        pos_eje = c["eje_clinico"]
        pos_page = str(c.get("pagina_pdf", ""))
        neg_chunk: Optional[Dict[str, Any]] = None
        neg_type = "Hard Negative Intra-Guia"

        # Preferir hard negative intra-guía en página distinta (más exigente para el encoder)
        for cand_i in top_candidates:
            cand = corpus[cand_i]
            if cand["chunk_id"] == cid:
                continue
            if cand["guia_archivo"] == pos_doc and str(cand.get("pagina_pdf", "")) != pos_page and len(cand.get("texto", "")) >= 200:
                neg_chunk = cand
                neg_type = "Hard Negative Intra-Guia"
                break

        # Fallback: hard negative intra-eje
        if neg_chunk is None:
            for cand_i in top_candidates:
                cand = corpus[cand_i]
                if cand["chunk_id"] == cid:
                    continue
                if cand["eje_clinico"] == pos_eje and len(cand.get("texto", "")) >= 200:
                    neg_chunk = cand
                    neg_type = "Hard Negative Intra-Eje"
                    break

        if neg_chunk is None:
            cand = corpus[rng.randrange(len(corpus))]
            if cand["chunk_id"] != cid:
                neg_chunk = cand
                neg_type = "Negative Aleatorio"
            else:
                continue

        triplets.append({
            "id": f"triplet_v3_{len(triplets)+1:05d}",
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
        })

    print(f"[INFO] Total tripletas v3 únicas construidas: {len(triplets)} (0% queries duplicadas)", flush=True)

    # 4. Split estratificado por eje_clinico: 70% train / 15% val / 15% test_blind
    by_eje: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for t in triplets:
        by_eje[t["eje_clinico"]].append(t)

    train_set, val_set, test_set = [], [], []
    for eje, items in sorted(by_eje.items()):
        rng.shuffle(items)
        n = len(items)
        n_train = int(n * 0.70)
        n_val = int(n * 0.15)
        train_set.extend(items[:n_train])
        val_set.extend(items[n_train : n_train + n_val])
        test_set.extend(items[n_train + n_val :])

    rng.shuffle(train_set)
    rng.shuffle(val_set)
    rng.shuffle(test_set)

    DATASETS_DIR.mkdir(parents=True, exist_ok=True)
    outputs = {
        "retrieval_train_v3.json": train_set,
        "retrieval_val_v3.json": val_set,
        "retrieval_test_blind_v3.json": test_set,
    }
    checksum_lines = []
    for fname, payload in outputs.items():
        fpath = DATASETS_DIR / fname
        raw_bytes = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        fpath.write_bytes(raw_bytes)
        sha = hashlib.sha256(raw_bytes).hexdigest()
        checksum_lines.append(f"{sha}  {fname}")
        print(f"  [SAVED] {fname}: {len(payload)} tripletas | sha256={sha[:16]}...", flush=True)

    (DATASETS_DIR / "checksums_v3.sha256").write_text("\n".join(checksum_lines) + "\n", encoding="utf-8")
    print("[DONE] Dataset v3 generado con éxito.", flush=True)


if __name__ == "__main__":
    main()
