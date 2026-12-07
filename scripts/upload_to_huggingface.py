#!/usr/bin/env python3
"""
Ateneo+ — Script Automatizado de Publicación en Hugging Face Hub (MLOps v4).

Sube a Hugging Face (por defecto namespace `doiceladev`):
1. El modelo denso BGE-M3 fine-tuned (`backend/data/models/ateneo-bge-m3-ecuador-v4`) a un Model Repo.
2. La base vectorial ChromaDB v4 (`backend/data/chroma_db_v4`, `chromadb 0.6.3`, 9,082 vectores)
   empaquetada como `chroma_db_v4.zip` junto con `benchmark_v4_results.json` a un Dataset Repo.

Uso:
  python scripts/upload_to_huggingface.py --username doiceladev --token hf_...
  # o con variable de entorno HF_TOKEN:
  python scripts/upload_to_huggingface.py --username doiceladev
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import zipfile
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if Path("/app/data").exists() and (Path("/app/data/chroma_db_v4").exists() or Path("/app/data/models").exists()):
    BACKEND_DATA_DIR = Path("/app/data")
else:
    BACKEND_DATA_DIR = ROOT_DIR / "backend" / "data"

BENCHMARK_SUMMARY_PATH = ROOT_DIR / "docs" / "1_tablas_latex" / "benchmark_summary.json"


def compress_chroma_db(chroma_dir: Path, output_zip: Path) -> Path:
    """Comprime ChromaDB en un archivo zip limpio (excluyendo temporales WAL/SHM)."""
    print(f"-> Empaquetando {chroma_dir.name} en {output_zip.name}...")
    with zipfile.ZipFile(output_zip, "w", zipfile.ZIP_DEFLATED) as z:
        for file_path in chroma_dir.rglob("*"):
            if file_path.is_file() and not file_path.name.endswith((".db-wal", ".db-shm")) and file_path.name != ".gitkeep":
                arcname = file_path.relative_to(BACKEND_DATA_DIR).as_posix()
                z.write(file_path, arcname)
    size_mb = output_zip.stat().st_size / (1024 * 1024)
    print(f"   [OK] {chroma_dir.name} empaquetado: {size_mb:.2f} MB")
    return output_zip


def build_model_card(version: str, benchmark: dict) -> str:
    s = benchmark.get("summary", {})
    w_base = benchmark.get("wilcoxon_v4_vs_base", {})
    w_v3 = benchmark.get("wilcoxon_v4_vs_v3", {})
    corpus_n = benchmark.get("corpus_size", 9082)
    gpcs_n = benchmark.get("unique_gpcs", 52)
    test_n = benchmark.get("test_size", 381)
    gpu_name = benchmark.get("gpu", "NVIDIA A100-SXM4-40GB")

    rows = []
    for key in (
        "BM25 Puro",
        "BAAI/bge-m3 (Base)",
        "Ateneo-BGE-M3 v3",
        "Ateneo-BGE-M3 v4 (FT)",
        "Ensamble Híbrido RRF v4",
    ):
        if key in s:
            m = s[key]
            bold = key in ("Ateneo-BGE-M3 v4 (FT)", "Ensamble Híbrido RRF v4")
            fmt = (lambda v: f"**{v}**") if bold else str
            rows.append(
                f"| {fmt(key)} | {fmt(m['Hit@1'])} | {fmt(m['Hit@3'])} | {fmt(m['Hit@5'])} | {fmt(m['MRR@5'])} | {fmt(m['NDCG@5'])} |"
            )

    table_md = "\n".join(rows)
    return f"""---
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

# Ateneo-BGE-M3-Ecuador {version}

Modelo de embeddings clínicos en español ajustado mediante aprendizaje contrastivo (`MultipleNegativesRankingLoss`, $\\tau=0.02$, `bf16`, `batch_size=32`, 5 épocas en `{gpu_name}`) sobre **{gpcs_n} documentos normativos oficiales de medicina del Ecuador** (`{corpus_n:,}` fragmentos deduplicados: GPCs del MSP, AIEPI, CNMB y protocolos clínicos nacionales).

## Evaluación Comparativa en Test Ciego {version} (`N = {test_n}` consultas clínicas sobre `{corpus_n:,}` chunks)

| Modelo / Arquitectura | Hit@1 (%) | Hit@3 (%) | Hit@5 (%) | MRR@5 (%) | NDCG@5 (%) |
|---|---:|---:|---:|---:|---:|
{table_md}

Prueba de Wilcoxon Signed-Rank (MRR@5):
- `v4` vs. `BAAI/bge-m3 (Base)`: `W = {w_base.get('w', 'N/A')}`, `p = {w_base.get('p_value', 'N/A')}`
- `v4` vs. `Ateneo-BGE-M3 v3`: `W = {w_v3.get('w', 'N/A')}`, `p = {w_v3.get('p_value', 'N/A')}`
"""


def upload_artifacts(
    username: str,
    version: str = "v4",
    token: str = "",
    upload_model: bool = True,
    upload_chroma: bool = True,
) -> None:
    try:
        from huggingface_hub import HfApi, login
    except ImportError:
        print("[ERROR] huggingface_hub no está instalado. Instalar con: pip install huggingface_hub")
        sys.exit(1)

    hf_token = token or os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACE_HUB_TOKEN") or ""
    if hf_token:
        login(token=hf_token)

    api = HfApi(token=hf_token or None)

    try:
        user_info = api.whoami()
        authenticated_user = user_info.get("name", username)
        print(f"[OK] Sesión autenticada en Hugging Face como: {authenticated_user}")
    except Exception as e:
        print(f"[ERROR] No se pudo autenticar en Hugging Face: {e}")
        print("Proporciona --token hf_..., define HF_TOKEN en tu entorno o ejecuta 'huggingface-cli login'.")
        sys.exit(1)

    namespace = username or authenticated_user
    model_dir = BACKEND_DATA_DIR / "models" / f"ateneo-bge-m3-ecuador-{version}"
    chroma_dir = BACKEND_DATA_DIR / f"chroma_db_{version}"
    benchmark = (
        json.loads(BENCHMARK_SUMMARY_PATH.read_text(encoding="utf-8"))
        if BENCHMARK_SUMMARY_PATH.exists()
        else {}
    )
    corpus_n = benchmark.get("corpus_size", 9082)
    gpcs_n = benchmark.get("unique_gpcs", 52)

    if upload_model:
        if not model_dir.exists() or not (model_dir / "model.safetensors").exists():
            print(f"[ERROR] No se encontró el modelo entrenado en {model_dir}")
            sys.exit(1)

        model_repo_id = f"{namespace}/ateneo-bge-m3-ecuador-{version}"
        print(f"\n[1/2] Subiendo modelo a Hugging Face: {model_repo_id}")
        if benchmark:
            (model_dir / "README.md").write_text(build_model_card(version, benchmark), encoding="utf-8")

        api.create_repo(repo_id=model_repo_id, repo_type="model", exist_ok=True, private=False)
        api.upload_folder(
            folder_path=str(model_dir),
            repo_id=model_repo_id,
            repo_type="model",
            commit_message=f"feat(model): publicar ateneo-bge-m3-ecuador-{version} ({gpcs_n} docs MSP Ecuador, {corpus_n} chunks)",
        )
        print(f"   [OK] Modelo publicado: https://huggingface.co/{model_repo_id}")

    if upload_chroma:
        if not chroma_dir.exists() or not (chroma_dir / "chroma.sqlite3").exists():
            print(f"[ERROR] No se encontró ChromaDB en {chroma_dir}")
            sys.exit(1)

        chroma_repo_id = f"{namespace}/ateneo-chroma-{version}"
        print(f"\n[2/2] Subiendo ChromaDB {version} a Hugging Face: {chroma_repo_id}")

        zip_dest = BACKEND_DATA_DIR / f"chroma_db_{version}.zip"
        try:
            compress_chroma_db(chroma_dir, zip_dest)
            api.create_repo(repo_id=chroma_repo_id, repo_type="dataset", exist_ok=True, private=False)
            api.upload_file(
                path_or_fileobj=str(zip_dest),
                path_in_repo=f"chroma_db_{version}.zip",
                repo_id=chroma_repo_id,
                repo_type="dataset",
                commit_message=f"feat(dataset): ChromaDB {version} ({corpus_n} chunks, {gpcs_n} docs MSP Ecuador, chromadb 0.6.3)",
            )
            if BENCHMARK_SUMMARY_PATH.exists():
                api.upload_file(
                    path_or_fileobj=str(BENCHMARK_SUMMARY_PATH),
                    path_in_repo=f"benchmark_{version}_results.json",
                    repo_id=chroma_repo_id,
                    repo_type="dataset",
                    commit_message=f"docs(benchmark): publicar resultados empíricos {version}",
                )

            dataset_readme = f"""---
license: apache-2.0
task_categories:
- question-answering
- information-retrieval
language:
- es
tags:
- clinical
- rag
- ec-msp
- chromadb
size_categories:
- 1K<n<10K
---

# Ateneo+ — Base Vectorial ChromaDB {version} (MSP Ecuador)

Base vectorial persistente SQLite/HNSW (`chromadb 0.6.3`) con **{corpus_n:,} fragmentos normativos** extraídos de **{gpcs_n} documentos oficiales** del Ministerio de Salud Pública del Ecuador, indexados con `ateneo-bge-m3-ecuador-{version}`.

## Contenido
- `chroma_db_{version}.zip`: Colección `gpc_msp_{version}` (métrica coseno, 1,024 dimensiones).
- `benchmark_{version}_results.json`: Métricas empíricas en test ciego y pruebas de Wilcoxon Signed-Rank.

## Aprovisionamiento en Ateneo+
```bash
python scripts/setup_mlops_artifacts.py --version {version}
```
"""
            api.upload_file(
                path_or_fileobj=dataset_readme.encode("utf-8"),
                path_in_repo="README.md",
                repo_id=chroma_repo_id,
                repo_type="dataset",
                commit_message=f"docs: dataset card ChromaDB {version}",
            )
            print(f"   [OK] ChromaDB {version} publicado: https://huggingface.co/datasets/{chroma_repo_id}")
        finally:
            if zip_dest.exists():
                zip_dest.unlink()

    print("\n[DONE] Publicación en Hugging Face Hub completada.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Publicar artefactos MLOps de Ateneo+ en Hugging Face Hub")
    parser.add_argument("--username", default="doiceladev", help="Namespace o usuario en Hugging Face")
    parser.add_argument("--version", choices=["v3", "v4"], default="v4", help="Versión MLOps a publicar")
    parser.add_argument("--token", default="", help="Token de escritura HF (o usar env HF_TOKEN)")
    parser.add_argument("--skip-model", action="store_true", help="Omitir subida del modelo BGE-M3")
    parser.add_argument("--skip-chroma", action="store_true", help="Omitir subida de ChromaDB")
    args = parser.parse_args()

    upload_artifacts(
        username=args.username,
        version=args.version,
        token=args.token,
        upload_model=not args.skip_model,
        upload_chroma=not args.skip_chroma,
    )
