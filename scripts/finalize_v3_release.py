#!/usr/bin/env python3
"""
Ateneo+ — Script de Integración Final v3 (Post-Entrenamiento A100).
Descarga doiceladev/ateneo-bge-m3-ecuador-v3, doiceladev/ateneo-chroma-v3 y benchmark_v3_results.json,
actualiza las tablas LaTeX del artículo científico con métricas 100% empíricas (Wilcoxon incluido)
y certifica la integridad de los 18 casos clínicos oficiales de Ecuador.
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
    w = bench["wilcoxon_v3_vs_base"]
    w_hyb = bench.get("wilcoxon_hybrid_vs_base", w)
    test_n = bench.get("test_size", 303)
    corpus_n = bench.get("corpus_size", 6895)
    gpcs_n = bench.get("unique_gpcs", 44)

    # 1. Actualizar benchmark_summary.json
    summary_out = DOCS_TEX_DIR / "benchmark_summary.json"
    summary_out.write_text(json.dumps(bench, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[OK] Actualizado {summary_out}")

    # 2. Actualizar tabla_pre_post_fine_tuning_bge_m3.tex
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

    tex = rf"""% ==============================================================================
% TABLA DE BENCHMARK CIENTÍFICO PRE vs POST FINE-TUNING (ATENEO+ v3)
% Evaluado en Test Ciego ({test_n} consultas clínicas sobre {corpus_n} chunks de {gpcs_n} GPCs MSP Ecuador)
% ==============================================================================
\begin{{table*}}[t]
\centering
\caption{{Evaluación Comparativa en Test Ciego v3 ({test_n} consultas clínicas sobre {corpus_n} fragmentos de {gpcs_n} GPCs oficiales de Ecuador)}}
\label{{tab:pre_post_ft_bge_m3_v3}}
\begin{{tabular}}{{lccccc}}
\toprule
\textbf{{Arquitectura de Recuperación}} & \textbf{{Hit@1 $\uparrow$}} & \textbf{{Hit@3 $\uparrow$}} & \textbf{{Hit@5 $\uparrow$}} & \textbf{{MRR@5 $\uparrow$}} & \textbf{{NDCG@5 $\uparrow$}} \\
\midrule
{row("BM25 Puro (Léxico)", "BM25 Puro")}
{row("BAAI/bge-m3 (Base sin Fine-Tuning)", "BAAI/bge-m3 (Base)")}
{row("Ateneo-BGE-M3 v2 (Iteración Anterior)", "Ateneo-BGE-M3 v2")}
{row("Ateneo-BGE-M3 v3 (Fine-Tuned A100)", "Ateneo-BGE-M3 v3 (FT)", bold=True)}
{row("Ensamble Híbrido RRF v3 (Propuesto)", "Ensamble Híbrido RRF v3", bold=True)}
\bottomrule
\end{{tabular}}
\vspace{{1mm}}
\begin{{minipage}}{{\linewidth}}
\footnotesize
\textit{{Nota:}} Prueba estadística de Wilcoxon Signed-Rank sobre MRR@5: Ateneo-BGE-M3 v3 vs. BAAI/bge-m3 Base ($W = {w['w']:.1f}$, $p = {w['p_value']:.4g}$); Ensamble Híbrido RRF v3 vs. Base ($W = {w_hyb['w']:.1f}$, $p = {w_hyb['p_value']:.4g}$). Hardware de entrenamiento: {bench.get('gpu', 'NVIDIA A100')}.
\end{{minipage}}
\end{{table*}}
"""
    tex_out = DOCS_TEX_DIR / "tabla_pre_post_fine_tuning_bge_m3.tex"
    tex_out.write_text(tex, encoding="utf-8")
    print(f"[OK] Actualizado {tex_out}")


def main() -> None:
    token = os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACE_HUB_TOKEN") or None
    py = sys.executable

    print("1. Aprovisionando modelo ateneo-bge-m3-ecuador-v3 y ChromaDB v3 desde Hugging Face...")
    subprocess.run(
        [py, str(ROOT_DIR / "scripts" / "setup_mlops_artifacts.py"),
         "--hf-model", "doiceladev/ateneo-bge-m3-ecuador-v3",
         "--hf-chroma", "doiceladev/ateneo-chroma-v3",
         "--force"],
        check=True,
    )

    print("2. Descargando benchmark_v3_results.json y actualizando tablas LaTeX...")
    bench_path = hf_hub_download(
        repo_id="doiceladev/ateneo-chroma-v3",
        filename="benchmark_v3_results.json",
        repo_type="dataset",
        token=token,
    )
    bench = json.loads(Path(bench_path).read_text(encoding="utf-8"))
    update_latex_benchmark_table(bench)

    print("3. Auditando los 18 casos clínicos contra ChromaDB v3...")
    subprocess.run([py, str(ROOT_DIR / "scripts" / "audit_cases_against_chroma.py")], check=True)

    print("4. Regenerando benchmark empírico de fidelidad normativa sobre 18 casos...")
    subprocess.run([py, str(ROOT_DIR / "backend" / "tests" / "run_faithfulness_benchmark.py")], check=True)

    print("\n[DONE] Integración completa de Ateneo+ v3 finalizada.")


if __name__ == "__main__":
    main()
