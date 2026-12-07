#!/usr/bin/env python3
"""
Ateneo+ — Pipeline GPU en Google Colab para:
  1. Fine-Tuning Contrastivo (MNRL) de BAAI/bge-m3 -> ateneo-bge-m3-ecuador-v4
  2. Evaluación Científica Comparativa en Test Ciego v4 (9,082 chunks / 51 documentos MSP Ecuador):
       - BM25 Puro
       - BAAI/bge-m3 (Base)
       - Ateneo-BGE-M3 v3 (doiceladev/ateneo-bge-m3-ecuador-v3)
       - Ateneo-BGE-M3 v4 (Fine-Tuned)
       - Ensamble Híbrido RRF v4 (Dense v4 + BM25 + RRF k=60)
     + Prueba de Wilcoxon Signed-Rank.
  3. Indexación completa de ChromaDB v4 (gpc_msp_v4) + compresión chroma_db_v4.zip.
  4. Publicación automática a Hugging Face Hub (doiceladev/ateneo-bge-m3-ecuador-v4 y doiceladev/ateneo-chroma-v4).
"""

from __future__ import annotations

import json
import math
import os
import re
import shutil
import sqlite3
import time
import unicodedata
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
import torch
from datasets import Dataset
from huggingface_hub import HfApi
from rank_bm25 import BM25Okapi
from scipy.stats import wilcoxon
from sentence_transformers import (
    SentenceTransformer,
    SentenceTransformerTrainer,
    SentenceTransformerTrainingArguments,
)
from sentence_transformers.evaluation import InformationRetrievalEvaluator
from sentence_transformers.losses import CachedMultipleNegativesRankingLoss, MultipleNegativesRankingLoss
from sentence_transformers.training_args import BatchSamplers

WORK_DIR = Path("/content/ateneo_v4")
MODEL_OUT_DIR = WORK_DIR / "ateneo-bge-m3-ecuador-v4"
CHROMA_OUT_DIR = WORK_DIR / "chroma_db_v4"
CHROMA_ZIP_PATH = WORK_DIR / "chroma_db_v4.zip"
BENCHMARK_OUT_PATH = WORK_DIR / "benchmark_v4_results.json"

HF_NAMESPACE = os.getenv("HF_NAMESPACE", "doiceladev")
HF_TOKEN = os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACE_HUB_TOKEN") or ""

SEED = 42
torch.manual_seed(SEED)
np.random.seed(SEED)


def tokenize_medical(text: str) -> List[str]:
    norm = unicodedata.normalize("NFD", (text or "").lower())
    norm = "".join(c for c in norm if unicodedata.category(c) != "Mn")
    return [w for w in re.findall(r"[a-z0-9]{2,}", norm)]


def sanitize_st_configs(model_dir: Path) -> None:
    """Normaliza JSONs para máxima compatibilidad entre sentence-transformers 3.x y 5.x."""
    modules_file = model_dir / "modules.json"
    if modules_file.exists():
        data = json.loads(modules_file.read_text(encoding="utf-8"))
        for item in data:
            t = item.get("type", "")
            if "Transformer" in t:
                item["type"] = "sentence_transformers.models.Transformer"
            elif "Pooling" in t:
                item["type"] = "sentence_transformers.models.Pooling"
            elif "Normalize" in t:
                item["type"] = "sentence_transformers.models.Normalize"
        modules_file.write_text(json.dumps(data, indent=2), encoding="utf-8")

    sbert_cfg = model_dir / "sentence_bert_config.json"
    if sbert_cfg.exists():
        data = json.loads(sbert_cfg.read_text(encoding="utf-8"))
        clean = {
            "max_seq_length": data.get("max_seq_length", 512),
            "do_lower_case": data.get("do_lower_case", False),
        }
        sbert_cfg.write_text(json.dumps(clean, indent=2), encoding="utf-8")

    pool_cfg = model_dir / "1_Pooling" / "config.json"
    if pool_cfg.exists():
        data = json.loads(pool_cfg.read_text(encoding="utf-8"))
        if "embedding_dimension" in data:
            data["word_embedding_dimension"] = data.pop("embedding_dimension")
        pool_cfg.write_text(json.dumps(data, indent=2), encoding="utf-8")


def build_val_evaluator(val_data: List[Dict[str, Any]]) -> InformationRetrievalEvaluator:
    corpus, queries, relevant = {}, {}, {}
    text_to_id = {}
    for i, item in enumerate(val_data, 1):
        qid = f"q_{i:04d}"
        queries[qid] = item["query"].strip()
        for key in ("pos", "neg"):
            txt = item[key].strip()
            if txt not in text_to_id:
                did = f"d_{len(text_to_id)+1:05d}"
                text_to_id[txt] = did
                corpus[did] = txt
        relevant[qid] = {text_to_id[item["pos"].strip()]}

    return InformationRetrievalEvaluator(
        queries=queries,
        corpus=corpus,
        relevant_docs=relevant,
        name="ateneo_ecuador_v4_val",
        mrr_at_k=[5, 10],
        ndcg_at_k=[5, 10],
        accuracy_at_k=[1, 3, 5],
        precision_recall_at_k=[5],
        show_progress_bar=False,
    )


def compute_ir_metrics(ranks: List[int]) -> Dict[str, float]:
    n = max(1, len(ranks))
    h1 = sum(1 for r in ranks if r == 1) / n * 100.0
    h3 = sum(1 for r in ranks if 1 <= r <= 3) / n * 100.0
    h5 = sum(1 for r in ranks if 1 <= r <= 5) / n * 100.0
    mrr5 = sum((1.0 / r) if 1 <= r <= 5 else 0.0 for r in ranks) / n * 100.0
    ndcg5 = sum((1.0 / math.log2(r + 1)) if 1 <= r <= 5 else 0.0 for r in ranks) / n * 100.0
    return {
        "Hit@1": round(h1, 2),
        "Hit@3": round(h3, 2),
        "Hit@5": round(h5, 2),
        "MRR@5": round(mrr5, 2),
        "NDCG@5": round(ndcg5, 2),
    }


def eval_dense_on_corpus(
    model: SentenceTransformer,
    corpus_texts: List[str],
    corpus_ids: List[str],
    test_data: List[Dict[str, Any]],
    batch_size: int = 64,
) -> Tuple[List[int], List[List[int]]]:
    print("   -> Codificando corpus completo...", flush=True)
    corpus_emb = model.encode(
        corpus_texts,
        batch_size=batch_size,
        normalize_embeddings=True,
        show_progress_bar=False,
        convert_to_numpy=True,
    )
    queries = [t["query"] for t in test_data]
    query_emb = model.encode(
        queries,
        batch_size=batch_size,
        normalize_embeddings=True,
        show_progress_bar=False,
        convert_to_numpy=True,
    )
    sims = np.matmul(query_emb, corpus_emb.T)  # (Q, C)
    ranks: List[int] = []
    top20_lists: List[List[int]] = []
    cid_to_idx = {cid: idx for idx, cid in enumerate(corpus_ids)}
    for qi, t in enumerate(test_data):
        target_idx = cid_to_idx.get(t["chunk_id"], -1)
        row = sims[qi]
        top_idx = np.argpartition(-row, 20)[:20]
        top_sorted = top_idx[np.argsort(-row[top_idx])].tolist()
        top20_lists.append(top_sorted)
        if target_idx in top_sorted[:5]:
            ranks.append(top_sorted.index(target_idx) + 1)
        else:
            ranks.append(-1)
    return ranks, top20_lists


def eval_bm25_on_corpus(
    bm25: BM25Okapi,
    corpus_ids: List[str],
    test_data: List[Dict[str, Any]],
) -> Tuple[List[int], List[List[int]]]:
    ranks: List[int] = []
    top20_lists: List[List[int]] = []
    cid_to_idx = {cid: idx for idx, cid in enumerate(corpus_ids)}
    for t in test_data:
        target_idx = cid_to_idx.get(t["chunk_id"], -1)
        scores = bm25.get_scores(tokenize_medical(t["query"]))
        top_idx = np.argpartition(-scores, 20)[:20]
        top_sorted = top_idx[np.argsort(-scores[top_idx])].tolist()
        top20_lists.append(top_sorted)
        if target_idx in top_sorted[:5]:
            ranks.append(top_sorted.index(target_idx) + 1)
        else:
            ranks.append(-1)
    return ranks, top20_lists


def eval_hybrid_rrf(
    dense_top20: List[List[int]],
    bm25_top20: List[List[int]],
    corpus_ids: List[str],
    test_data: List[Dict[str, Any]],
    k_rrf: float = 60.0,
) -> List[int]:
    ranks: List[int] = []
    cid_to_idx = {cid: idx for idx, cid in enumerate(corpus_ids)}
    for qi, t in enumerate(test_data):
        target_idx = cid_to_idx.get(t["chunk_id"], -1)
        rrf: Dict[int, float] = {}
        for r, idx in enumerate(dense_top20[qi], 1):
            rrf[idx] = rrf.get(idx, 0.0) + 1.0 / (k_rrf + r)
        for r, idx in enumerate(bm25_top20[qi], 1):
            rrf[idx] = rrf.get(idx, 0.0) + 1.0 / (k_rrf + r)
        fused = sorted(rrf.keys(), key=lambda x: rrf[x], reverse=True)[:5]
        ranks.append(fused.index(target_idx) + 1 if target_idx in fused else -1)
    return ranks


def index_chromadb_v4(model: SentenceTransformer, corpus: List[Dict[str, Any]]) -> None:
    import chromadb

    if CHROMA_OUT_DIR.exists():
        shutil.rmtree(CHROMA_OUT_DIR)
    CHROMA_OUT_DIR.mkdir(parents=True, exist_ok=True)

    print(f"\n[CHROMA] Indexando {len(corpus)} chunks en ChromaDB v4 (gpc_msp_v4)...", flush=True)
    client = chromadb.PersistentClient(path=str(CHROMA_OUT_DIR))
    col = client.create_collection(name="gpc_msp_v4", metadata={"hnsw:space": "cosine"})

    texts = [c["texto"] for c in corpus]
    embeddings = model.encode(
        texts,
        batch_size=64,
        normalize_embeddings=True,
        show_progress_bar=False,
        convert_to_numpy=True,
    )

    batch_size = 500
    for start in range(0, len(corpus), batch_size):
        end = min(len(corpus), start + batch_size)
        batch = corpus[start:end]
        ids = [c["chunk_id"] for c in batch]
        docs = [c["texto"] for c in batch]
        embs = embeddings[start:end].tolist()
        metas = []
        for c in batch:
            metas.append({
                "gpc_id": str(c.get("guia_archivo", "")),
                "gpc_titulo": str(c.get("guia_titulo", "")),
                "guia_fuente": str(c.get("guia_titulo", "")),
                "seccion": str(c.get("seccion", "General")),
                "pagina_pdf": int(c.get("pagina_pdf") or 1) if str(c.get("pagina_pdf", "")).isdigit() else 1,
                "pagina_impresa_real": int(c.get("pagina_impresa_real") or 1) if str(c.get("pagina_impresa_real", "")).isdigit() else 1,
                "cie10": str(c.get("cie10", "")),
                "cie11": str(c.get("cie11", "")),
                "eje_clinico": str(c.get("eje_clinico", "")),
                "anio": str(c.get("anio", "2019")),
            })
        col.add(ids=ids, documents=docs, embeddings=embs, metadatas=metas)
    print(f"[CHROMA] Total indexado: {col.count()} vectores.", flush=True)

    # Verificar integridad SQLite
    con = sqlite3.connect(str(CHROMA_OUT_DIR / "chroma.sqlite3"))
    con.execute("INSERT INTO embedding_fulltext_search(embedding_fulltext_search) VALUES('rebuild');")
    con.commit()
    ok = con.execute("PRAGMA integrity_check;").fetchone()[0]
    con.close()
    print(f"[CHROMA] PRAGMA integrity_check: {ok}", flush=True)

    # Empaquetar chroma_db_v4.zip
    with zipfile.ZipFile(CHROMA_ZIP_PATH, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in CHROMA_OUT_DIR.rglob("*"):
            if p.is_file():
                zf.write(p, arcname=f"chroma_db_v4/{p.relative_to(CHROMA_OUT_DIR).as_posix()}")
    print(f"[CHROMA] Zip generado: {CHROMA_ZIP_PATH} ({CHROMA_ZIP_PATH.stat().st_size // (1024*1024)} MB)", flush=True)


def publish_to_hf(benchmark: Dict[str, Any]) -> None:
    if not HF_TOKEN:
        print("[WARN] HF_TOKEN no definido; omitiendo publicación a Hugging Face.", flush=True)
        return

    api = HfApi(token=HF_TOKEN)
    model_repo = f"{HF_NAMESPACE}/ateneo-bge-m3-ecuador-v4"
    chroma_repo = f"{HF_NAMESPACE}/ateneo-chroma-v4"

    # Model Card científica
    s = benchmark["summary"]
    w = benchmark["wilcoxon_v4_vs_base"]
    w_v3 = benchmark["wilcoxon_v4_vs_v3"]
    corpus_n = benchmark["corpus_size"]
    gpcs_n = benchmark["unique_gpcs"]
    card = f"""---
language:
- es
license: apache-2.0
base_model: BAAI/bge-m3
tags:
- medical
- clinical-rag
- ecuador
- msp
- sentence-transformers
- bge-m3
---

# Ateneo-BGE-M3-Ecuador v4

Modelo de embeddings clínicos en español ajustado mediante aprendizaje contrastivo (`MultipleNegativesRankingLoss`, $\\tau=0.02$) sobre **{gpcs_n} documentos normativos oficiales de medicina del Ecuador** (`{corpus_n:,}` fragmentos deduplicados cubriendo desde Ciclo Básico hasta Internado Rotativo / CACES: GPCs del MSP, AIEPI, CNMB y protocolos clínicos nacionales).

## Evaluación Comparativa en Test Ciego v4 (`N = {benchmark['test_size']}` consultas clínicas sobre `{corpus_n:,}` chunks)

| Modelo / Arquitectura | Hit@1 (%) | Hit@3 (%) | Hit@5 (%) | MRR@5 (%) | NDCG@5 (%) |
|---|---:|---:|---:|---:|---:|
| BM25 Puro | {s['BM25 Puro']['Hit@1']} | {s['BM25 Puro']['Hit@3']} | {s['BM25 Puro']['Hit@5']} | {s['BM25 Puro']['MRR@5']} | {s['BM25 Puro']['NDCG@5']} |
| BAAI/bge-m3 (Base) | {s['BAAI/bge-m3 (Base)']['Hit@1']} | {s['BAAI/bge-m3 (Base)']['Hit@3']} | {s['BAAI/bge-m3 (Base)']['Hit@5']} | {s['BAAI/bge-m3 (Base)']['MRR@5']} | {s['BAAI/bge-m3 (Base)']['NDCG@5']} |
| Ateneo-BGE-M3 v3 | {s['Ateneo-BGE-M3 v3']['Hit@1']} | {s['Ateneo-BGE-M3 v3']['Hit@3']} | {s['Ateneo-BGE-M3 v3']['Hit@5']} | {s['Ateneo-BGE-M3 v3']['MRR@5']} | {s['Ateneo-BGE-M3 v3']['NDCG@5']} |
| **Ateneo-BGE-M3 v4 (FT)** | **{s['Ateneo-BGE-M3 v4 (FT)']['Hit@1']}** | **{s['Ateneo-BGE-M3 v4 (FT)']['Hit@3']}** | **{s['Ateneo-BGE-M3 v4 (FT)']['Hit@5']}** | **{s['Ateneo-BGE-M3 v4 (FT)']['MRR@5']}** | **{s['Ateneo-BGE-M3 v4 (FT)']['NDCG@5']}** |
| **Ensamble Híbrido RRF v4** | **{s['Ensamble Híbrido RRF v4']['Hit@1']}** | **{s['Ensamble Híbrido RRF v4']['Hit@3']}** | **{s['Ensamble Híbrido RRF v4']['Hit@5']}** | **{s['Ensamble Híbrido RRF v4']['MRR@5']}** | **{s['Ensamble Híbrido RRF v4']['NDCG@5']}** |

Prueba de Wilcoxon Signed-Rank (MRR@5):
- `v4` vs `BAAI/bge-m3 Base`: `W = {w['w']}`, `p = {w['p_value']:.6g}`
- `v4` vs `Ateneo-BGE-M3 v3`: `W = {w_v3['w']}`, `p = {w_v3['p_value']:.6g}`
"""
    (MODEL_OUT_DIR / "README.md").write_text(card, encoding="utf-8")

    print(f"\n[HF] Subiendo modelo a {model_repo}...", flush=True)
    api.create_repo(repo_id=model_repo, repo_type="model", exist_ok=True, private=False)
    api.upload_folder(
        folder_path=str(MODEL_OUT_DIR),
        repo_id=model_repo,
        repo_type="model",
        commit_message=f"Upload ateneo-bge-m3-ecuador-v4 trained on {gpcs_n} official Ecuador MSP documents ({corpus_n} chunks)",
    )
    print(f"[HF] Modelo publicado: https://huggingface.co/{model_repo}", flush=True)

    print(f"[HF] Subiendo ChromaDB v4 + benchmark a {chroma_repo}...", flush=True)
    api.create_repo(repo_id=chroma_repo, repo_type="dataset", exist_ok=True, private=False)
    api.upload_file(
        path_or_fileobj=str(CHROMA_ZIP_PATH),
        path_in_repo="chroma_db_v4.zip",
        repo_id=chroma_repo,
        repo_type="dataset",
        commit_message=f"Upload ChromaDB v4 index ({corpus_n} chunks, {gpcs_n} official Ecuador MSP documents)",
    )
    api.upload_file(
        path_or_fileobj=str(BENCHMARK_OUT_PATH),
        path_in_repo="benchmark_v4_results.json",
        repo_id=chroma_repo,
        repo_type="dataset",
        commit_message="Upload empirical blind test benchmark v4 results",
    )
    print(f"[HF] Dataset ChromaDB v4 publicado: https://huggingface.co/datasets/{chroma_repo}", flush=True)


def main() -> None:
    t_start = time.time()
    print("=" * 72)
    print(" ATENEO+ v4 — ENTRENAMIENTO GPU & BENCHMARK CIENTÍFICO (51 DOCS ECUADOR)")
    print("=" * 72, flush=True)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    gpu_name = torch.cuda.get_device_name(0) if device == "cuda" else "CPU"
    vram_gb = torch.cuda.get_device_properties(0).total_memory / (1024**3) if device == "cuda" else 0
    use_bf16 = device == "cuda" and vram_gb >= 20 and torch.cuda.is_bf16_supported()
    use_fp16 = device == "cuda" and not use_bf16
    print(f"[HW] Dispositivo: {device} ({gpu_name}, {vram_gb:.1f}GB) | bf16={use_bf16} | fp16={use_fp16}", flush=True)

    train_data = json.loads((WORK_DIR / "retrieval_train_v4.json").read_text(encoding="utf-8"))
    val_data = json.loads((WORK_DIR / "retrieval_val_v4.json").read_text(encoding="utf-8"))
    test_data = json.loads((WORK_DIR / "retrieval_test_blind_v4.json").read_text(encoding="utf-8"))
    corpus = json.loads((WORK_DIR / "chunks_corpus_v3.json").read_text(encoding="utf-8"))
    print(f"[DATA] train={len(train_data)} | val={len(val_data)} | test_blind={len(test_data)} | corpus={len(corpus)}", flush=True)

    # 1. Fine-Tuning Contrastivo (MNRL) de BAAI/bge-m3 a máxima potencia
    print("\n[TRAIN] Cargando BAAI/bge-m3...", flush=True)
    model = SentenceTransformer("BAAI/bge-m3", device=device)
    model.max_seq_length = 512 if vram_gb >= 20 else 384
    if vram_gb < 20 and hasattr(model[0].auto_model, "gradient_checkpointing_enable"):
        model[0].auto_model.gradient_checkpointing_enable()

    train_ds = Dataset.from_list([
        {"anchor": t["query"], "positive": t["pos"], "negative": t["neg"]}
        for t in train_data
    ])
    val_evaluator = build_val_evaluator(val_data)

    # En A100-80GB (>=60GB): MNRL puro sin gradient checkpointing.
    # En A100-40GB (20-60GB): mismo MNRL puro (bs=32, bf16, seq=512, 5 épocas) con gradient_checkpointing=True (~16GB VRAM).
    if vram_gb < 20:
        loss = CachedMultipleNegativesRankingLoss(model=model, scale=50.0, mini_batch_size=4)
        bs, grad_acc, epochs = 32, 1, 4
        optim_name = "adafactor"
        grad_ckpt = True
    else:
        loss = MultipleNegativesRankingLoss(model=model, scale=50.0)
        bs, grad_acc, epochs = 32, 1, 5
        optim_name = "adamw_torch"
        grad_ckpt = vram_gb < 60
        if grad_ckpt and hasattr(model[0].auto_model, "gradient_checkpointing_enable"):
            model[0].auto_model.gradient_checkpointing_enable()
    print(f"[TRAIN] VRAM={vram_gb:.1f}GB -> seq_len={model.max_seq_length}, epochs={epochs}, batch_size={bs}, optim={optim_name}, bf16={use_bf16}, grad_ckpt={grad_ckpt}", flush=True)

    ckpt_dir = WORK_DIR / "checkpoints_v4"
    args = SentenceTransformerTrainingArguments(
        output_dir=str(ckpt_dir),
        num_train_epochs=epochs,
        per_device_train_batch_size=bs,
        per_device_eval_batch_size=32 if vram_gb >= 20 else 16,
        gradient_accumulation_steps=grad_acc,
        learning_rate=2e-5,
        warmup_ratio=0.1,
        weight_decay=0.01,
        bf16=use_bf16,
        fp16=use_fp16,
        optim=optim_name,
        gradient_checkpointing=grad_ckpt,
        batch_sampler=BatchSamplers.NO_DUPLICATES,
        eval_strategy="epoch",
        save_strategy="epoch",
        save_total_limit=1,
        load_best_model_at_end=True,
        metric_for_best_model="eval_ateneo_ecuador_v4_val_cosine_mrr@10",
        greater_is_better=True,
        logging_steps=10,
        seed=SEED,
        report_to="none",
    )

    trainer = SentenceTransformerTrainer(
        model=model,
        args=args,
        train_dataset=train_ds,
        loss=loss,
        evaluator=val_evaluator,
    )
    trainer.train()

    if MODEL_OUT_DIR.exists():
        shutil.rmtree(MODEL_OUT_DIR)
    model.save_pretrained(str(MODEL_OUT_DIR))
    sanitize_st_configs(MODEL_OUT_DIR)
    print(f"[TRAIN] Modelo v4 guardado y sanitizado en {MODEL_OUT_DIR}", flush=True)

    # 2. Benchmark Científico Completo en Test Ciego v4 sobre los 9,082 chunks (51 documentos)
    print(f"\n[BENCHMARK] Evaluando 5 arquitecturas en Test Ciego v4 (corpus={len(corpus)} chunks)...", flush=True)
    corpus_texts = [c["texto"] for c in corpus]
    corpus_ids = [c["chunk_id"] for c in corpus]

    print("  1/5 BM25 Puro...", flush=True)
    bm25 = BM25Okapi([tokenize_medical(t) for t in corpus_texts])
    bm25_ranks, bm25_top20 = eval_bm25_on_corpus(bm25, corpus_ids, test_data)

    print("  2/5 BAAI/bge-m3 (Base)...", flush=True)
    base_model = SentenceTransformer("BAAI/bge-m3", device=device)
    base_model.max_seq_length = 512
    base_ranks, _ = eval_dense_on_corpus(base_model, corpus_texts, corpus_ids, test_data)
    del base_model
    torch.cuda.empty_cache()

    print("  3/5 Ateneo-BGE-M3 v3...", flush=True)
    v3_model = SentenceTransformer(f"{HF_NAMESPACE}/ateneo-bge-m3-ecuador-v3", device=device)
    v3_model.max_seq_length = 512
    v3_ranks, _ = eval_dense_on_corpus(v3_model, corpus_texts, corpus_ids, test_data)
    del v3_model
    torch.cuda.empty_cache()

    print("  4/5 Ateneo-BGE-M3 v4 (FT)...", flush=True)
    v4_ranks, v4_top20 = eval_dense_on_corpus(model, corpus_texts, corpus_ids, test_data)

    print("  5/5 Ensamble Híbrido RRF v4...", flush=True)
    hybrid_ranks = eval_hybrid_rrf(v4_top20, bm25_top20, corpus_ids, test_data, k_rrf=60.0)

    def _rr(rs):
        return [1.0 / r if 1 <= r <= 5 else 0.0 for r in rs]

    w_v4_base, p_v4_base = wilcoxon(_rr(v4_ranks), _rr(base_ranks))
    w_hyb_base, p_hyb_base = wilcoxon(_rr(hybrid_ranks), _rr(base_ranks))
    w_v4_v3, p_v4_v3 = wilcoxon(_rr(v4_ranks), _rr(v3_ranks))

    benchmark = {
        "corpus_size": len(corpus),
        "unique_gpcs": len(set(c["guia_archivo"] for c in corpus)),
        "train_size": len(train_data),
        "val_size": len(val_data),
        "test_size": len(test_data),
        "gpu": gpu_name,
        "elapsed_minutes": round((time.time() - t_start) / 60.0, 2),
        "summary": {
            "BM25 Puro": compute_ir_metrics(bm25_ranks),
            "BAAI/bge-m3 (Base)": compute_ir_metrics(base_ranks),
            "Ateneo-BGE-M3 v3": compute_ir_metrics(v3_ranks),
            "Ateneo-BGE-M3 v4 (FT)": compute_ir_metrics(v4_ranks),
            "Ensamble Híbrido RRF v4": compute_ir_metrics(hybrid_ranks),
        },
        "wilcoxon_v4_vs_base": {"w": float(w_v4_base), "p_value": float(p_v4_base)},
        "wilcoxon_hybrid_vs_base": {"w": float(w_hyb_base), "p_value": float(p_hyb_base)},
        "wilcoxon_v4_vs_v3": {"w": float(w_v4_v3), "p_value": float(p_v4_v3)},
    }
    BENCHMARK_OUT_PATH.write_text(json.dumps(benchmark, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\n=== RESUMEN BENCHMARK CIENTÍFICO v4 ===", flush=True)
    print(json.dumps(benchmark, indent=2, ensure_ascii=False), flush=True)

    # 3. Re-indexar ChromaDB v4 con el modelo v4
    index_chromadb_v4(model, corpus)

    # 4. Publicar en Hugging Face Hub
    publish_to_hf(benchmark)
    print(f"\n[ALL DONE] Pipeline completo v4 finalizado en {(time.time()-t_start)/60:.2f} min.", flush=True)


if __name__ == "__main__":
    main()
