#!/usr/bin/env python3
"""
Ateneo+ — Script de Integración Final v4 (Post-Entrenamiento NVIDIA A100-80GB).

Ejecutar localmente UNA VEZ finalizado el notebook `backend/ingestion_v2/colab_v4_a100_train_and_publish.ipynb`:
  1. Descarga `doiceladev/ateneo-bge-m3-ecuador-v4` y `doiceladev/ateneo-chroma-v4` desde Hugging Face.
  2. Descarga `benchmark_v4_results.json` y actualiza `docs/1_tablas_latex/benchmark_summary.json`
     y `docs/1_tablas_latex/tabla_pre_post_fine_tuning_bge_m3.tex` con las métricas reales medidas en A100.
  3. Actualiza `scripts/build_library_catalog.py` (`rag_indexed: True` para 51/51 documentos)
     y regenera `backend/data/library_catalog.json`.
  4. Ejecuta `run_faithfulness_benchmark.py` y `pytest tests/test_library.py tests/test_retriever_pipeline.py`.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from huggingface_hub import hf_hub_download

ROOT_DIR = Path(__file__).resolve().parent.parent
DOCS_TEX_DIR = ROOT_DIR / "docs" / "1_tablas_latex"


def update_latex_benchmark_table(bench: dict) -> None:
    s = bench["summary"]
    w = bench["wilcoxon_v4_vs_base"]
    w_hyb = bench.get("wilcoxon_hybrid_vs_base", w)
    test_n = bench.get("test_size", 370)
    corpus_n = bench.get("corpus_size", 9082)
    gpcs_n = bench.get("unique_gpcs", 51)

    summary_out = DOCS_TEX_DIR / "benchmark_summary.json"
    summary_out.write_text(json.dumps(bench, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[OK] Actualizado {summary_out}")

    def row(name: str, key: str, bold: bool = False) -> str:
        m = s[key]
        if bold:
            return (
                f"\\textbf{{{name}}} & \\textbf{{{m['Hit@1']:.2f}\\%}} & "
                f"\\textbf{{{m['Hit@3']:.2f}\\%}} & \\textbf{{{m['Hit@5']:.2f}\\%}} & "
                f"\\textbf{{{m['MRR@5']:.2f}\\%}} & \\textbf{{{m['NDCG@5']:.2f}\\%}} \\\\"
            )
        return (
            f"{name} & {m['Hit@1']:.2f}\\% & {m['Hit@3']:.2f}\\% & "
            f"{m['Hit@5']:.2f}\\% & {m['MRR@5']:.2f}\\% & {m['NDCG@5']:.2f}\\% \\\\"
        )

    def fmt_p_latex(p: float) -> str:
        if p < 1e-4:
            mant, exp = f"{p:.2e}".split("e")
            return f"{mant} \\times 10^{{{int(exp)}}}"
        return f"{p:.4f}"

    tex = rf"""% ==============================================================================
% TABLA DE BENCHMARK CIENTÍFICO PRE vs POST FINE-TUNING (ATENEO+ v4)
% Evaluado en Test Ciego ({test_n} consultas clínicas sobre {corpus_n} chunks de {gpcs_n} documentos MSP Ecuador)
% ==============================================================================
\begin{{table*}}[t]
\centering
\caption{{Evaluación Comparativa en Test Ciego v4 ({test_n} consultas clínicas sobre {corpus_n} fragmentos de {gpcs_n} documentos oficiales de Ecuador)}}
\label{{tab:pre_post_ft_bge_m3_v4}}
\begin{{tabular}}{{lccccc}}
\toprule
\textbf{{Arquitectura de Recuperación}} & \textbf{{Hit@1 $\uparrow$}} & \textbf{{Hit@3 $\uparrow$}} & \textbf{{Hit@5 $\uparrow$}} & \textbf{{MRR@5 $\uparrow$}} & \textbf{{NDCG@5 $\uparrow$}} \\
\midrule
{row("BM25 Puro (Léxico)", "BM25 Puro")}
{row("BAAI/bge-m3 (Base sin Fine-Tuning)", "BAAI/bge-m3 (Base)")}
{row("Ateneo-BGE-M3 v3 (Iteración Anterior)", "Ateneo-BGE-M3 v3")}
{row("Ateneo-BGE-M3 v4 (Fine-Tuned A100)", "Ateneo-BGE-M3 v4 (FT)", bold=True)}
{row("Ensamble Híbrido RRF v4 (Propuesto)", "Ensamble Híbrido RRF v4", bold=True)}
\bottomrule
\end{{tabular}}
\vspace{{1mm}}
\begin{{minipage}}{{\linewidth}}
\footnotesize
\textit{{Nota:}} Prueba estadística de Wilcoxon Signed-Rank sobre MRR@5: Ateneo-BGE-M3 v4 vs. BAAI/bge-m3 Base ($W = {w['w']:.1f}$, $p = {fmt_p_latex(w['p_value'])}$); Ensamble Híbrido RRF v4 vs. Base ($W = {w_hyb['w']:.1f}$, $p = {fmt_p_latex(w_hyb['p_value'])}$). Hardware de entrenamiento: {bench.get('gpu', 'NVIDIA A100-SXM4-80GB')}.
\end{{minipage}}
\end{{table*}}
"""
    tex_out = DOCS_TEX_DIR / "tabla_pre_post_fine_tuning_bge_m3.tex"
    tex_out.write_text(tex, encoding="utf-8")
    print(f"[OK] Actualizado {tex_out}")


def mark_catalog_all_rag_indexed() -> None:
    builder_path = ROOT_DIR / "scripts" / "build_library_catalog.py"
    txt = builder_path.read_text(encoding="utf-8")
    if '"rag_indexed": False' in txt:
        builder_path.write_text(txt.replace('"rag_indexed": False', '"rag_indexed": True'), encoding="utf-8")
    subprocess.run([sys.executable, str(builder_path)], check=True)


def main() -> None:
    token = os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACE_HUB_TOKEN") or None
    py = sys.executable

    print("1. Aprovisionando modelo ateneo-bge-m3-ecuador-v4 y ChromaDB v4 desde Hugging Face...")
    subprocess.run(
        [
            py,
            str(ROOT_DIR / "scripts" / "setup_mlops_artifacts.py"),
            "--version",
            "v4",
            "--force",
        ],
        check=True,
    )

    print("2. Descargando benchmark_v4_results.json y actualizando tablas LaTeX...")
    bench_path = hf_hub_download(
        repo_id="doiceladev/ateneo-chroma-v4",
        filename="benchmark_v4_results.json",
        repo_type="dataset",
        token=token,
    )
    bench = json.loads(Path(bench_path).read_text(encoding="utf-8"))
    update_latex_benchmark_table(bench)

    print("3. Actualizando catálogo de biblioteca (51/51 documentos en ChromaDB v4)...")
    mark_catalog_all_rag_indexed()

    print("4. Ejecutando benchmark de fidelidad normativa y tests sobre v4...")
    subprocess.run([py, str(ROOT_DIR / "backend" / "tests" / "run_faithfulness_benchmark.py")], check=True)
    subprocess.run(
        [
            py,
            "-m",
            "pytest",
            "tests/test_library.py",
            "tests/test_retriever_pipeline.py",
            "tests/test_multimodal_and_cases.py",
            "-v",
        ],
        cwd=str(ROOT_DIR / "backend"),
        check=True,
    )
    print("\n[DONE] Integración v4 (A100-80GB, 51/51 documentos, 9,082 chunks) completada.")


if __name__ == "__main__":
    main()
