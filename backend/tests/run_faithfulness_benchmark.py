"""
Runner de Benchmark de Fidelidad Normativa (Faithfulness Score / Anti-Alucinación)
Evalúa el anclaje normativo de las afirmaciones clínicas frente al cuerpo de las GPCs del MSP.
Genera la Tabla III en LaTeX (docs/tabla_faithfulness_paper.tex) y exporta resultados_faithfulness.json.
Referencia científica: Es et al. (2023), RAGAS: Automated Evaluation of Retrieval Augmented Generation.
"""

import os
import sys
import json
from pathlib import Path
from typing import Dict, Any, List

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# Asegurar importaciones del proyecto desde cualquier CWD
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from models.clinical_case import load_all_cases
from rag.retriever import retrieve_top_k_chunks
from evaluation.faithfulness_scorer import calculate_faithfulness_score

OUTPUT_TEX_PATH = Path(__file__).resolve().parent.parent.parent / "docs" / "1_tablas_latex" / "tabla_faithfulness_paper.tex"
OUTPUT_JSON_PATH = Path(__file__).resolve().parent / "resultados_faithfulness.json"

# Afirmaciones clínicas verificables extraídas de las conductas normadas por cada GPC Ecuador
CLINICAL_CLAIMS_BY_CASE: Dict[str, Dict[str, List[str]]] = {
    "case_preeclampsia_01": {
        "aciertos": [
            "Identificación de preeclampsia con criterios de severidad por presión arterial y proteinuria significativa",
            "Indicación de sulfato de magnesio para prevención de eclampsia y control de hipertensión severa"
        ],
        "omisiones": [
            "Monitoreo de diuresis horaria, reflejos osteotendinosos y vigilancia de toxicidad por magnesio"
        ],
    },
    "case_hemorragia_01": {
        "aciertos": [
            "Reconocimiento de atonía uterina como causa principal de hemorragia posparto inmediata",
            "Administración inmediata de uterotónicos como oxitocina o misoprostol y masaje uterino"
        ],
        "omisiones": [
            "Reanimación hemodinámica con cristaloides y vigilancia continua del sangrado posparto"
        ],
    },
    "case_tb_01": {
        "aciertos": [
            "Identificación de sintomático respiratorio con tos persistente, pérdida de peso y sudoración nocturna",
            "Confirmación diagnóstica bacteriológica de tuberculosis pulmonar y esquema terapéutico antituberculoso"
        ],
        "omisiones": [
            "Control bacteriológico de seguimiento durante el tratamiento de tuberculosis"
        ],
    },
    "case_vih_01": {
        "aciertos": [
            "Confirmación diagnóstica de infección por VIH mediante pruebas serológicas y evaluación de carga viral o CD4",
            "Inicio de terapia antirretroviral de primera línea según la guía de atención integral de VIH"
        ],
        "omisiones": [
            "Tamizaje de infecciones oportunistas y profilaxis según recuento de linfocitos CD4"
        ],
    },
    "case_hta_01": {
        "aciertos": [
            "Clasificación de hipertensión arterial y evaluación de riesgo cardiovascular y daño de órgano blanco",
            "Prescripción de tratamiento antihipertensivo y controles médicos periódicos de presión arterial"
        ],
        "omisiones": [
            "Modificaciones de estilo de vida y seguimiento mensual durante los primeros meses"
        ],
    },
    "case_erc_01": {
        "aciertos": [
            "Evaluación de enfermedad renal crónica en paciente con diabetes e hipertensión arterial",
            "Medición de tasa de filtración glomerular y albuminuria para clasificación y manejo renal"
        ],
        "omisiones": [
            "Control estricto de factores de progresión y criterios de referencia a nefrología"
        ],
    },
    "case_ehirn_01": {
        "aciertos": [
            "Identificación de factores de riesgo perinatales y diagnóstico de encefalopatía hipóxico-isquémica neonatal",
            "Valoración neurológica temprana para definir necesidad de hipotermia terapéutica"
        ],
        "omisiones": [
            "Monitoreo neurológico continuo y control metabólico en unidad neonatal"
        ],
    },
    "case_nac_01": {
        "aciertos": [
            "Evaluación clínica de neumonía adquirida en la comunidad en niños y criterios de gravedad",
            "Selección de antibioticoterapia empírica adecuada para neumonía bacteriana pediátrica"
        ],
        "omisiones": [
            "Vigilancia de saturación de oxígeno, hidratación y signos de alarma respiratoria"
        ],
    },
    "case_sepsis_neonatal_01": {
        "aciertos": [
            "Identificación de ruptura prematura de membranas prolongada como factor de riesgo de sepsis neonatal",
            "Evaluación clínica y de laboratorio para decidir inicio de antibioticoterapia empírica en el recién nacido"
        ],
        "omisiones": [
            "Reevaluación clínica y microbiológica seriada durante las primeras horas de hospitalización"
        ],
    },
    "case_aborto_01": {
        "aciertos": [
            "Diagnóstico clínico de aborto espontáneo incompleto mediante anamnesis y examen físico",
            "Evaluación de diagnóstico diferencial como embarazo ectópico y selección de conducta de evacuación"
        ],
        "omisiones": [
            "Verificación de grupo sanguíneo, factor Rh y consejería postaborto"
        ],
    },
}


def _evaluate_mode_faithfulness(cases: list, retrieval_mode: str) -> Dict[str, Any]:
    evaluations = []
    for case in cases:
        query = f"{case.titulo}. {case.enunciado[:260]}"
        chunks = retrieve_top_k_chunks(
            query=query,
            guia_filtro=case.guia_asociada,
            top_k=3,
            retrieval_mode=retrieval_mode,
        )
        claims = CLINICAL_CLAIMS_BY_CASE.get(
            case.id,
            {
                "aciertos": [
                    f"Evaluación diagnóstica clínica de {case.titulo.lower()}",
                    f"Conducta terapéutica y manejo inicial basado en criterios clínicos de {case.titulo.lower()}",
                ],
                "omisiones": [
                    "Seguimiento clínico, control evolutivo y vigilancia de signos de alarma",
                ],
            },
        )
        score_data = calculate_faithfulness_score(
            aciertos=claims["aciertos"],
            omisiones=claims["omisiones"],
            chunk_normativo_texto=chunks,
        )
        evaluations.append({
            "case_id": case.id,
            "titulo": case.titulo,
            "guia_asociada": case.guia_asociada,
            "faithfulness_score": score_data["faithfulness_score"],
            "grounded_claims": score_data["grounded_claims"],
            "total_claims": score_data["total_claims"],
            "grounded_pct": score_data["grounded_percentage"],
            "nivel": score_data["grounding_level"],
        })
    avg_f = sum(e["faithfulness_score"] for e in evaluations) / max(1, len(evaluations))
    return {
        "retrieval_mode": retrieval_mode,
        "promedio_faithfulness_score": round(avg_f, 4),
        "promedio_fidelidad_porcentaje": round(avg_f * 100.0, 2),
        "total_casos_evaluados": len(evaluations),
        "casos_alto_grounding": sum(1 for e in evaluations if e["faithfulness_score"] >= 0.80),
        "grounded_claims_total": sum(e["grounded_claims"] for e in evaluations),
        "total_claims_total": sum(e["total_claims"] for e in evaluations),
        "detalles": evaluations,
    }


def run_faithfulness_benchmark() -> Dict[str, Any]:
    print("\n" + "="*70)
    print(" INICIANDO BENCHMARK FORMAL DE FIDELIDAD NORMATIVA (FAITHFULNESS SCORE)")
    print("="*70)

    cases = load_all_cases()
    sparse_res = _evaluate_mode_faithfulness(cases, "sparse_only")
    dense_res = _evaluate_mode_faithfulness(cases, "dense_only")
    hybrid_res = _evaluate_mode_faithfulness(cases, "hybrid")

    for e in hybrid_res["detalles"]:
        print(f"  [OK] Caso: {e['case_id']:24s} | Fidelidad: {e['grounded_pct']:5.1f}% | Nivel: {e['nivel']}")

    results = {
        "promedio_faithfulness_score": hybrid_res["promedio_faithfulness_score"],
        "promedio_fidelidad_porcentaje": hybrid_res["promedio_fidelidad_porcentaje"],
        "total_casos_evaluados": hybrid_res["total_casos_evaluados"],
        "casos_alto_grounding": hybrid_res["casos_alto_grounding"],
        "comparativa_modos": {
            "sparse_only": {k: v for k, v in sparse_res.items() if k != "detalles"},
            "dense_only": {k: v for k, v in dense_res.items() if k != "detalles"},
            "hybrid": {k: v for k, v in hybrid_res.items() if k != "detalles"},
        },
        "detalles": hybrid_res["detalles"],
    }

    with open(OUTPUT_JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f"\n  [JSON] Resultados guardados en: {OUTPUT_JSON_PATH}")

    generate_faithfulness_latex_table(results)
    return results


def generate_faithfulness_latex_table(results: Dict[str, Any]):
    os.makedirs(OUTPUT_TEX_PATH.parent, exist_ok=True)
    comp = results.get("comparativa_modos", {})
    sp = comp.get("sparse_only", {})
    dn = comp.get("dense_only", {})
    hy = comp.get("hybrid", {})

    def _row(label: str, d: Dict[str, Any], bold: bool = False) -> str:
        pct = float(d.get("promedio_fidelidad_porcentaje", 0.0))
        ungrounded = max(0.0, round(100.0 - pct, 1))
        gc = int(d.get("grounded_claims_total", 0))
        tc = int(d.get("total_claims_total", 0))
        lvl = "Alto Grounding Normativo" if pct >= 80.0 else ("Grounding Moderado" if pct >= 60.0 else "Grounding Parcial")
        if bold:
            return f"\\textbf{{{label}}} & \\textbf{{{pct:.1f}\\%}} & \\textbf{{{gc} / {tc}}} & \\textbf{{{ungrounded:.1f}\\%}} & \\textbf{{{lvl}}} \\\\"
        return f"{label} & {pct:.1f}\\% & {gc} / {tc} & {ungrounded:.1f}\\% & {lvl} \\\\"

    from rag.retriever import get_chroma_client, CHROMA_COLLECTION_NAME
    collection_name = CHROMA_COLLECTION_NAME
    collection_tex = str(collection_name).replace("_", "\\_")
    model_ver = "v4" if collection_name == "gpc_msp_v4" else ("v3" if collection_name == "gpc_msp_v3" else "v2")
    try:
        total_chunks = get_chroma_client().get_or_create_collection(collection_name).count()
    except Exception:
        total_chunks = 0
    chroma_label = f"ChromaDB ({collection_tex}, {total_chunks:,} chunks de GPC Ecuador)" if total_chunks else f"ChromaDB ({collection_tex})"

    tex_content = f"""% Tabla III: Evaluación Empírica de Fidelidad Normativa RAG (Faithfulness Score)
% Generada automáticamente por Ateneo+ MLOps Pipeline (100% métricas medidas)
\\begin{{table}}[htbp]
\\centering
\\caption{{Auditoría Empírica de Grounding Normativo frente a las GPC de Ecuador ({results['total_casos_evaluados']} casos clínicos)}}
\\label{{tab:faithfulness_results}}
\\begin{{tabular}}{{lcccc}}
\\hline
\\textbf{{Configuración de Recuperación}} & \\textbf{{Fidelidad (Faithfulness)}} & \\textbf{{Afirmaciones Grounded}} & \\textbf{{Tasa No Anclada}} & \\textbf{{Nivel de Seguridad}} \\\\
\\hline
{_row("Sparse BM25 Solo (Léxico)", sp)}
{_row(f"Dense Fine-Tuned Solo (Ateneo-BGE-M3 {model_ver})", dn)}
{_row(f"Ateneo+ RAG Híbrido (Dense FT {model_ver} + BM25 + RRF)", hy, bold=True)}
\\hline
\\end{{tabular}}
\\vspace{{1mm}}
\\begin{{minipage}}{{\\linewidth}}
\\footnotesize
\\textit{{Nota:}} Todas las cifras corresponden a mediciones empíricas directas sobre los {results['total_casos_evaluados']} casos clínicos del catálogo contra fragmentos top-3 recuperados de {chroma_label}.
\\end{{minipage}}
\\end{{table}}
"""
    with open(OUTPUT_TEX_PATH, "w", encoding="utf-8") as f:
        f.write(tex_content)
    print(f"  [TEX] Tabla LaTeX exportada exitosamente a: {OUTPUT_TEX_PATH}")

if __name__ == "__main__":
    run_faithfulness_benchmark()
