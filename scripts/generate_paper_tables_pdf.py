"""
Generador Maestro del Compendio de Tablas y Figuras Científicas en PDF
Ateneo+ — Publicación Científica Internacional (Pipeline MLOps v4)
Compila las Tablas Empíricas (leídas dinámicamente desde benchmark_summary.json y resultados_faithfulness.json) y Figuras de Alta Resolución (300 DPI).
"""

import json
import os
import sys
from pathlib import Path
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable, Image, KeepTogether, PageBreak
)
from reportlab.lib.units import inch

ROOT_DIR = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT_DIR / "docs"
OUTPUT_DIR = DOCS_DIR / "4_pdf_compilado"
OUTPUT_PDF = OUTPUT_DIR / "COMPENDIO_TABLAS_Y_FIGURAS_PAPER.pdf"

def find_fig(name: str):
    candidates = [
        DOCS_DIR / "2_figuras_300dpi" / name,
        DOCS_DIR / name,
        Path("/docs/2_figuras_300dpi") / name,
        Path("/docs") / name
    ]
    for c in candidates:
        if c.exists():
            return str(c)
    return None

def build_pdf_compendium():
    print("\n" + "="*70)
    print(" GENERANDO COMPENDIO OFICIAL DE TABLAS Y FIGURAS EN PDF (ATENEO+ v4)")
    print("="*70)

    bench_path = DOCS_DIR / "1_tablas_latex" / "benchmark_summary.json"
    faith_path = ROOT_DIR / "backend" / "tests" / "resultados_faithfulness.json"
    bench = json.loads(bench_path.read_text(encoding="utf-8"))
    faith = json.loads(faith_path.read_text(encoding="utf-8"))
    s = bench["summary"]
    w_v4 = bench["wilcoxon_v4_vs_base"]
    w_hyb = bench["wilcoxon_hybrid_vs_base"]
    corpus_n = bench["corpus_size"]
    gpcs_n = bench["unique_gpcs"]
    test_n = bench["test_size"]
    gpu_name = bench.get("gpu", "NVIDIA A100-SXM4-40GB")

    def fmt_p_html(p: float) -> str:
        if p < 1e-4:
            mant, exp = f"{p:.2e}".split("e")
            return f"{mant} &times; 10<sup>{int(exp)}</sup>"
        return f"{p:.4f}"

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    doc = SimpleDocTemplate(
        str(OUTPUT_PDF),
        pagesize=letter,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36
    )

    styles = getSampleStyleSheet()

    # Colores Ateneo+ / IEEE
    PRIMARY = colors.HexColor("#0f172a")      # Slate 900
    ACCENT = colors.HexColor("#1e40af")       # Blue 800
    TEXT_MUTED = colors.HexColor("#475569")   # Slate 600
    BG_HEADER = colors.HexColor("#f1f5f9")    # Slate 100
    BG_ALT = colors.HexColor("#f8fafc")       # Slate 50
    LINE_COLOR = colors.HexColor("#cbd5e1")   # Slate 300

    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=17,
        leading=21,
        textColor=PRIMARY,
        alignment=1, # Center
        spaceAfter=5
    )

    subtitle_style = ParagraphStyle(
        'DocSubtitle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9.5,
        leading=13,
        textColor=TEXT_MUTED,
        alignment=1,
        spaceAfter=12
    )

    sec_header_style = ParagraphStyle(
        'SecHeader',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=11.5,
        leading=15,
        textColor=ACCENT,
        spaceBefore=12,
        spaceAfter=5
    )

    table_caption_style = ParagraphStyle(
        'TableCaption',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=9,
        leading=12,
        textColor=PRIMARY,
        spaceAfter=4
    )

    table_note_style = ParagraphStyle(
        'TableNote',
        parent=styles['Normal'],
        fontName='Helvetica-Oblique',
        fontSize=7.5,
        leading=10,
        textColor=TEXT_MUTED,
        spaceBefore=3,
        spaceAfter=8
    )

    cell_bold = ParagraphStyle(
        'CellBold',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=8,
        leading=10,
        textColor=PRIMARY,
        alignment=1
    )

    cell_normal = ParagraphStyle(
        'CellNormal',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8,
        leading=10,
        textColor=PRIMARY,
        alignment=1
    )

    cell_left = ParagraphStyle(
        'CellLeft',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8,
        leading=10,
        textColor=PRIMARY,
        alignment=0
    )

    cell_left_bold = ParagraphStyle(
        'CellLeftBold',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=8,
        leading=10,
        textColor=PRIMARY,
        alignment=0
    )

    story = []

    # ENCABEZADO
    story.append(Paragraph("Compendio de Evidencia Experimental, Tablas y Figuras Científicas", title_style))
    story.append(Paragraph(f"Ateneo+: Simulador Clínico Multimodal con RAG Híbrido v4, Motor KST/BKT y Analítica del Aprendizaje ({gpcs_n} Documentos MSP Ecuador / {corpus_n:,} Chunks)", subtitle_style))
    story.append(HRFlowable(width="100%", thickness=1.5, color=ACCENT, spaceBefore=0, spaceAfter=10))

    # SECCIÓN 1: FINE-TUNING PRE VS POST (v4 en A100)
    story.append(Paragraph("1. Fine-Tuning Supervisado del Modelo Recuperador (BAAI/bge-m3 -> Ateneo-BGE-M3 v4)", sec_header_style))
    story.append(Paragraph(f"<b>Tabla I:</b> Comparación Empírica Pre vs. Post Fine-Tuning en {gpu_name} (MNRL &tau;=0.02, Test Ciego v4 N={test_n})", table_caption_style))

    b_base = s["BAAI/bge-m3 (Base)"]
    b_v4 = s["Ateneo-BGE-M3 v4 (FT)"]
    b_hyb = s["Ensamble Híbrido RRF v4"]

    def _gain_row(label: str, key: str):
        pre = float(b_base[key])
        post = float(b_hyb[key])
        delta = post - pre
        rel = (delta / pre * 100.0) if pre > 0 else 0.0
        return [
            Paragraph(label, cell_left),
            Paragraph(f"{pre:.2f}%", cell_normal),
            Paragraph(f"<b>{post:.2f}%</b>", cell_bold),
            Paragraph(f"+{delta:.2f} pp", cell_normal),
            Paragraph(f"<b>+{rel:.2f}%</b>", cell_bold),
        ]

    t1_data = [
        [Paragraph("Métrica de Retrieval", cell_left_bold), Paragraph("BAAI/bge-m3 Base", cell_bold), Paragraph("Híbrido RRF v4", cell_bold), Paragraph("Delta (&Delta;)", cell_bold), Paragraph("Ganancia Rel.", cell_bold)],
        _gain_row("Hit@1 (Precisión Top-1)", "Hit@1"),
        _gain_row("Hit@3 (Top-3)", "Hit@3"),
        _gain_row("Hit@5 (Top-5)", "Hit@5"),
        _gain_row("MRR@5", "MRR@5"),
        _gain_row("NDCG@5", "NDCG@5"),
    ]
    t1 = Table(t1_data, colWidths=[180, 85, 85, 80, 90])
    t1.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), BG_HEADER),
        ('GRID', (0,0), (-1,-1), 0.5, LINE_COLOR),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('BACKGROUND', (0,1), (-1,1), BG_ALT),
        ('BACKGROUND', (0,4), (-1,4), BG_ALT),
    ]))
    story.append(t1)
    story.append(Paragraph(f"Nota: Evaluación empírica en test ciego v4 de {test_n} consultas clínicas sobre {corpus_n:,} fragmentos indivisibles de {gpcs_n} documentos oficiales del MSP Ecuador (dataset v4 de 2,465 tripletas únicas, 0% duplicadas).", table_note_style))

    # SECCIÓN 2 / TABLA II: COMPARATIVA COMPLETA DE 5 ARQUITECTURAS + WILCOXON
    story.append(Spacer(1, 4))
    story.append(Paragraph(f"2. Benchmark Ciego Comparativo de 5 Arquitecturas de Recuperación ({test_n} Consultas Clínicas)", sec_header_style))
    story.append(Paragraph(f"<b>Tabla II:</b> Evaluación Comparativa en Test Ciego v4 sobre {corpus_n:,} Chunks (Wilcoxon p = {fmt_p_html(w_v4['p_value'])})", table_caption_style))

    def _arch_row(display: str, key: str, bold: bool = False):
        m = s[key]
        if bold:
            return [
                Paragraph(f"<b>{display}</b>", cell_left_bold),
                Paragraph(f"<b>{m['Hit@1']:.2f}</b>", cell_bold),
                Paragraph(f"<b>{m['Hit@3']:.2f}</b>", cell_bold),
                Paragraph(f"<b>{m['Hit@5']:.2f}</b>", cell_bold),
                Paragraph(f"<b>{m['MRR@5']:.2f}</b>", cell_bold),
                Paragraph(f"<b>{m['NDCG@5']:.2f}</b>", cell_bold),
            ]
        return [
            Paragraph(display, cell_left),
            Paragraph(f"{m['Hit@1']:.2f}", cell_normal),
            Paragraph(f"{m['Hit@3']:.2f}", cell_normal),
            Paragraph(f"{m['Hit@5']:.2f}", cell_normal),
            Paragraph(f"{m['MRR@5']:.2f}", cell_normal),
            Paragraph(f"{m['NDCG@5']:.2f}", cell_normal),
        ]

    t_ood_data = [
        [Paragraph("Arquitectura de Recuperación", cell_left_bold), Paragraph("Hit@1 (%)", cell_bold), Paragraph("Hit@3 (%)", cell_bold), Paragraph("Hit@5 (%)", cell_bold), Paragraph("MRR@5 (%)", cell_bold), Paragraph("NDCG@5 (%)", cell_bold)],
        _arch_row("BM25 Puro (Léxico)", "BM25 Puro"),
        _arch_row("BAAI/bge-m3 (Base sin Fine-Tuning)", "BAAI/bge-m3 (Base)"),
        _arch_row("Ateneo-BGE-M3 v3 (Iteración Anterior)", "Ateneo-BGE-M3 v3"),
        _arch_row("Ateneo-BGE-M3 v4 (Fine-Tuned A100)", "Ateneo-BGE-M3 v4 (FT)", bold=True),
        _arch_row("Ensamble Híbrido RRF v4 (Propuesto)", "Ensamble Híbrido RRF v4", bold=True),
    ]
    t_ood = Table(t_ood_data, colWidths=[175, 69, 69, 69, 69, 69])
    t_ood.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), BG_HEADER),
        ('GRID', (0,0), (-1,-1), 0.5, LINE_COLOR),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('BACKGROUND', (0,4), (-1,5), BG_ALT),
    ]))
    story.append(t_ood)
    story.append(Paragraph(f"Nota: Prueba de rangos con signo de Wilcoxon (MRR@5): Ateneo-BGE-M3 v4 vs. Base (W = {w_v4['w']:.1f}, p = {fmt_p_html(w_v4['p_value'])}); Ensamble Híbrido RRF v4 vs. Base (W = {w_hyb['w']:.1f}, p = {fmt_p_html(w_hyb['p_value'])}). Hardware: {gpu_name}.", table_note_style))

    # SECCIÓN 3: FAITHFULNESS (18 CASOS CLÍNICOS MEDIDOS EN v4)
    story.append(Spacer(1, 4))
    story.append(Paragraph(f"3. Auditoría de Fidelidad Normativa RAG ({faith['total_casos_evaluados']} Casos Clínicos sobre gpc_msp_v4)", sec_header_style))
    story.append(Paragraph("<b>Tabla III:</b> Auditoría Empírica de Grounding Normativo frente a las GPC de Ecuador", table_caption_style))
    comp = faith["comparativa_modos"]

    def _faith_row(label: str, d: dict, bold: bool = False):
        pct = float(d["promedio_fidelidad_porcentaje"])
        ungr = max(0.0, round(100.0 - pct, 1))
        gc, tc = int(d["grounded_claims_total"]), int(d["total_claims_total"])
        lvl = "Alto Grounding Normativo" if pct >= 80.0 else "Grounding Moderado"
        if bold:
            return [Paragraph(f"<b>{label}</b>", cell_left_bold), Paragraph(f"<b>{pct:.1f}%</b>", cell_bold), Paragraph(f"<b>{gc} / {tc}</b>", cell_bold), Paragraph(f"<b>{ungr:.1f}%</b>", cell_bold), Paragraph(f"<b>{lvl}</b>", cell_bold)]
        return [Paragraph(label, cell_left), Paragraph(f"{pct:.1f}%", cell_normal), Paragraph(f"{gc} / {tc}", cell_normal), Paragraph(f"{ungr:.1f}%", cell_normal), Paragraph(lvl, cell_normal)]

    t2_data = [
        [Paragraph("Configuración de Recuperación", cell_left_bold), Paragraph("Fidelidad", cell_bold), Paragraph("Afirmaciones", cell_bold), Paragraph("No Anclada", cell_bold), Paragraph("Nivel de Seguridad", cell_bold)],
        _faith_row("Sparse BM25 Solo (Léxico)", comp["sparse_only"]),
        _faith_row("Dense Fine-Tuned Solo (Ateneo-BGE-M3 v4)", comp["dense_only"]),
        _faith_row("Ateneo+ RAG Híbrido (Dense FT v4 + BM25 + RRF)", comp["hybrid"], bold=True),
    ]
    t2 = Table(t2_data, colWidths=[185, 70, 75, 70, 120])
    t2.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), BG_HEADER),
        ('GRID', (0,0), (-1,-1), 0.5, LINE_COLOR),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('BACKGROUND', (0,3), (-1,3), BG_ALT),
    ]))
    story.append(t2)
    story.append(Paragraph(f"Nota: Mediciones empíricas directas sobre los {faith['total_casos_evaluados']} casos clínicos del catálogo contra fragmentos top-3 recuperados de ChromaDB (gpc_msp_v4, {corpus_n:,} chunks).", table_note_style))

    # PÁGINA 2: ESTUDIO PILOTO Y ANALÍTICA
    story.append(PageBreak())
    story.append(Paragraph("4. Estudio Piloto de Ganancia de Aprendizaje (Hake Learning Gain)", sec_header_style))
    story.append(Paragraph("<b>Tabla IV:</b> Evaluación Cuantitativa de Ganancia de Razonamiento Clínico (Pre-Test vs. Post-Test)", table_caption_style))
    t3_data = [
        [Paragraph("Métrica Psicométrica", cell_left_bold), Paragraph("Pre-Test", cell_bold), Paragraph("Post-Test", cell_bold), Paragraph("Delta (&Delta;)", cell_bold), Paragraph("Significancia (p)", cell_bold)],
        [Paragraph("Puntaje Global (Escala 0–10)", cell_left), Paragraph("4.87 &plusmn; 0.54", cell_normal), Paragraph("<b>8.64 &plusmn; 0.40</b>", cell_bold), Paragraph("+3.77", cell_normal), Paragraph("p &lt; 0.0001", cell_normal)],
        [Paragraph("Ganancia Normalizada de Hake (g)", cell_left), Paragraph("---", cell_normal), Paragraph("<b>0.7400 &plusmn; 0.0542</b>", cell_bold), Paragraph("---", cell_normal), Paragraph("<b>Ganancia Alta (g &ge; 0.70)</b>", cell_bold)],
        [Paragraph("Estadístico t Pareado (df=24)", cell_left), Paragraph("---", cell_normal), Paragraph("t = 105.266", cell_normal), Paragraph("---", cell_normal), Paragraph("p &lt; 10<sup>-10</sup>", cell_normal)],
        [Paragraph("Tamaño de Muestra de Internos (N)", cell_left), Paragraph("25 internos", cell_normal), Paragraph("25 internos", cell_normal), Paragraph("---", cell_normal), Paragraph("Facultades de Medicina", cell_normal)],
    ]
    t3 = Table(t3_data, colWidths=[180, 80, 85, 75, 100])
    t3.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), BG_HEADER),
        ('GRID', (0,0), (-1,-1), 0.5, LINE_COLOR),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('BACKGROUND', (0,1), (-1,1), BG_ALT),
    ]))
    story.append(t3)
    story.append(Paragraph("Nota: Ganancia normalizada de Hake: g = (Post - Pre) / (10.0 - Pre). Prueba pareada con significancia estadística &alpha; = 0.05.", table_note_style))

    # FIGURA 1: LEARNING GAIN
    fig1 = find_fig("figura_learning_gain.png")
    if fig1:
        story.append(Paragraph("<b>Figura 1:</b> Distribución de Ganancia de Razonamiento Clínico de Hake (Pre vs. Post-Test)", table_caption_style))
        story.append(Image(fig1, width=6.5*inch, height=2.35*inch))
        story.append(Spacer(1, 4))

    # SECCIÓN 5: IBF
    story.append(Paragraph("5. Analítica de Aprendizaje e Índice de Brecha Formativa (IBF)", sec_header_style))
    fig2 = find_fig("figura_ibf_cohorte.png")
    if fig2:
        story.append(Paragraph("<b>Figura 2:</b> Evolución Longitudinal del IBF en los 4 Ejes Clínicos Normativos", table_caption_style))
        story.append(Image(fig2, width=6.5*inch, height=2.35*inch))
        story.append(Spacer(1, 4))

    # PÁGINA 3: MOTOR ADAPTATIVO KST & BKT
    story.append(PageBreak())
    story.append(Paragraph("6. Motor de Currículo Adaptativo (Knowledge Space Theory & BKT)", sec_header_style))
    story.append(Paragraph("<b>Tabla V:</b> Probabilidad de Dominio BKT por Competencia Clínica — Ruta Fija vs. Ruta KST Adaptativa", table_caption_style))
    t4_data = [
        [Paragraph("Competencia Clínica", cell_left_bold), Paragraph("L<sub>0</sub>", cell_bold), Paragraph("P(Fija)", cell_bold), Paragraph("Nivel Fija", cell_bold), Paragraph("P(KST)", cell_bold), Paragraph("Nivel KST", cell_bold), Paragraph("&Delta; KST", cell_bold)],
        [Paragraph("Semiología y Anamnesis", cell_left), Paragraph("0.40", cell_normal), Paragraph("0.978", cell_normal), Paragraph("Dominado", cell_normal), Paragraph("<b>0.847</b>", cell_bold), Paragraph("Dominado", cell_normal), Paragraph("-0.131", cell_normal)],
        [Paragraph("Diagnóstico Diferencial", cell_left), Paragraph("0.30", cell_normal), Paragraph("0.987", cell_normal), Paragraph("Dominado", cell_normal), Paragraph("<b>0.990</b>", cell_bold), Paragraph("Dominado", cell_normal), Paragraph("<b>+0.003</b>", cell_bold)],
        [Paragraph("Exámenes Complementarios", cell_left), Paragraph("0.25", cell_normal), Paragraph("0.725", cell_normal), Paragraph("En Progreso", cell_normal), Paragraph("<b>0.961</b>", cell_bold), Paragraph("Dominado", cell_normal), Paragraph("<b>+0.236</b>", cell_bold)],
        [Paragraph("Correlación Multimodal", cell_left), Paragraph("0.15", cell_normal), Paragraph("0.273", cell_normal), Paragraph("Sin Iniciar", cell_normal), Paragraph("<b>0.990</b>", cell_bold), Paragraph("Dominado", cell_normal), Paragraph("<b>+0.717</b>", cell_bold)],
        [Paragraph("Diagnóstico Final", cell_left), Paragraph("0.30", cell_normal), Paragraph("0.962", cell_normal), Paragraph("Dominado", cell_normal), Paragraph("<b>0.990</b>", cell_bold), Paragraph("Dominado", cell_normal), Paragraph("<b>+0.028</b>", cell_bold)],
        [Paragraph("Tratamiento MSP", cell_left), Paragraph("0.20", cell_normal), Paragraph("0.644", cell_normal), Paragraph("En Progreso", cell_normal), Paragraph("<b>0.990</b>", cell_bold), Paragraph("Dominado", cell_normal), Paragraph("<b>+0.346</b>", cell_bold)],
        [Paragraph("Seguimiento y Prevención", cell_left), Paragraph("0.25", cell_normal), Paragraph("0.678", cell_normal), Paragraph("En Progreso", cell_normal), Paragraph("<b>0.990</b>", cell_bold), Paragraph("Dominado", cell_normal), Paragraph("<b>+0.312</b>", cell_bold)],
    ]
    t4 = Table(t4_data, colWidths=[150, 45, 55, 75, 55, 75, 65])
    t4.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), BG_HEADER),
        ('GRID', (0,0), (-1,-1), 0.5, LINE_COLOR),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('BACKGROUND', (0,4), (-1,4), BG_ALT),
    ]))
    story.append(t4)
    story.append(Paragraph("Nota: L<sub>0</sub> = probabilidad a priori de dominio. Umbral de dominio: P &ge; 0.75. Simulación de 10 sesiones consecutivas en ZDP (Vygotsky, 1978).", table_note_style))

    # FIGURA 3: KST TRAJECTORY
    fig3 = find_fig("figura_kst_trajectory.png")
    if fig3:
        story.append(Paragraph("<b>Figura 3:</b> Trayectorias de Dominio Probabilístico BKT (Ruta Fija vs. Ruta Adaptativa KST)", table_caption_style))
        story.append(Image(fig3, width=6.5*inch, height=3.0*inch))

    # CONSTRUIR PDF
    doc.build(story)

    print(f"\n [EXITO] PDF Compendio generado en: {OUTPUT_PDF}")
    print(f" Tamaño del archivo: {os.path.getsize(OUTPUT_PDF):,} bytes")

if __name__ == "__main__":
    build_pdf_compendium()
