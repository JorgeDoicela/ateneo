"""
Generador determinista del Catálogo Curricular de la Biblioteca Clínica Oficial de Ecuador (Ateneo+).

Escanea los PDFs reales verificados en `backend/data/raw_pdfs/`, valida su existencia física,
conteo de páginas y tamaño mediante PyMuPDF (`pymupdf`), y produce `backend/data/library_catalog.json`
estructurado por los 4 niveles formativos de la carrera de Medicina en Ecuador (Semestres 1-12 / CACES).
"""

from __future__ import annotations

import json
import os
import re
import unicodedata
from pathlib import Path
from typing import Any, Dict, List

import pymupdf

REPO_ROOT = Path(__file__).resolve().parent.parent
RAW_PDFS_DIR = REPO_ROOT / "backend" / "data" / "raw_pdfs"
OUTPUT_CATALOG = REPO_ROOT / "backend" / "data" / "library_catalog.json"


LEVEL_DEFINITIONS: List[Dict[str, Any]] = [
    {
        "level": 1,
        "code": "ciclo_basico",
        "name": "Ciclo Básico y Salud Pública",
        "semester_range": "1.º – 3.º Semestre",
        "short_label": "Nivel 1 · Sem. 1–3",
        "description": (
            "Fundamentos del Sistema Nacional de Salud de Ecuador, bioética y consentimiento informado, "
            "bioseguridad, inmunizaciones (ENI), nutrición, salud bucal y atención primaria preventiva."
        ),
    },
    {
        "level": 2,
        "code": "ciclo_preclinico",
        "name": "Ciclo Preclínico y Semiología",
        "semester_range": "4.º – 6.º Semestre",
        "short_label": "Nivel 2 · Sem. 4–6",
        "description": (
            "Farmacología normativa (CNMB), semiología clínica, diagnóstico ambulatorio prevalente en "
            "primer nivel de atención, control prenatal, HTA, DM2, NAC y salud mental básica."
        ),
    },
    {
        "level": 3,
        "code": "ciclo_clinico",
        "name": "Ciclo Clínico y Especialidades",
        "semester_range": "7.º – 10.º Semestre",
        "short_label": "Nivel 3 · Sem. 7–10",
        "description": (
            "Manejo hospitalario de medicina interna, gineco-obstetricia, pediatría, infectología "
            "(TB, VIH), enfermedad renal crónica, reumatología y atención integral de la infancia (AIEPI)."
        ),
    },
    {
        "level": 4,
        "code": "internado_caces",
        "name": "Internado Rotativo y CACES",
        "semester_range": "11.º – 12.º Semestre",
        "short_label": "Nivel 4 · Sem. 11–12",
        "description": (
            "Emergencias críticas obstétricas y neonatales (Código Rojo/Azul, sepsis neonatal, EHIRN), "
            "oncología, cuidados paliativos complejos y enfermedades raras de alta complejidad."
        ),
    },
]


# Curaduría académica exacta indexada por nombre de archivo normalizado (sin acentos, minúsculas)
CURATED_DOCS: List[Dict[str, Any]] = [
    # =========================================================================
    # NIVEL 1 — CICLO BÁSICO Y SALUD PÚBLICA (1.º – 3.º Semestre)
    # =========================================================================
    {
        "id": "doc_consentimiento_informado_msp",
        "match_filename": "Norma_Consentimiento_Informado_MSP.pdf",
        "title": "Modelo de Gestión y Norma Técnica de Consentimiento Informado (A.M. 5316)",
        "subtitle": "Marco bioético y legal ecuatoriano para la autonomía del paciente y práctica clínica segura.",
        "level": 1,
        "area": "Salud Pública y Bioética",
        "year": 2016,
        "cie10_codes": [],
        "competencies": ["Bioética clínica", "Derechos del paciente", "Documentación médico-legal"],
        "related_case_ids": [],
        "rag_indexed": False,
    },
    {
        "id": "doc_manual_inmunizaciones_msp",
        "match_filename": "Manual_Inmunizaciones_MSP_Ecuador.pdf",
        "title": "Manual de Inmunizaciones para la Salud — Estrategia Nacional (ENI)",
        "subtitle": "Esquema Nacional de Vacunación de Ecuador, cadena de frío, conservación y administración de biológicos.",
        "level": 1,
        "area": "Salud Pública y Bioética",
        "year": 2025,
        "cie10_codes": ["Z23", "Z27"],
        "competencies": ["Esquema Nacional de Vacunación", "Cadena de frío", "Inmunología aplicada"],
        "related_case_ids": [],
        "rag_indexed": False,
    },
    {
        "id": "doc_bioseguridad_vacunacion_msp",
        "match_filename": "Plan_Bioseguridad_Vacunacion_MSP.pdf",
        "title": "Plan Nacional de Medidas de Bioseguridad y Educomunicación en Salud",
        "subtitle": "Precauciones estándar, prevención de transmisión infecciosa y comunicación de riesgos sanitarios.",
        "level": 1,
        "area": "Salud Pública y Bioética",
        "year": 2021,
        "cie10_codes": ["Z29"],
        "competencies": ["Bioseguridad hospitalaria", "Promoción de la salud", "Prevención primaria"],
        "related_case_ids": [],
        "rag_indexed": False,
    },
    {
        "id": "doc_atencion_integral_ninez_msp",
        "match_filename": "Manual_Atencion_Integral_Ninez_MSP.pdf",
        "title": "Manual de Atención Integral a la Niñez — MSP Ecuador",
        "subtitle": "Evaluación del crecimiento, desarrollo psicomotor, tamizaje neonatal y control del niño sano.",
        "level": 1,
        "area": "Pediatría y Neonatología",
        "year": 2019,
        "cie10_codes": ["Z00.1"],
        "competencies": ["Control de niño sano", "Antropometría pediátrica", "Desarrollo infantil"],
        "related_case_ids": [],
        "rag_indexed": False,
    },
    {
        "id": "doc_estrategia_salud_mental_msp",
        "match_filename": "Manual_Atencion_Salud_Mental_MSP.pdf",
        "title": "Estrategia Integral de Salud Mental en el Sistema Nacional de Salud",
        "subtitle": "Promoción del bienestar psicosocial, prevención comunitaria y red de atención en salud mental.",
        "level": 1,
        "area": "Salud Mental y Neurología",
        "year": 2025,
        "cie10_codes": ["F99"],
        "competencies": ["Salud mental comunitaria", "Tamizaje psicosocial", "Enfoque MAIS-FCI"],
        "related_case_ids": ["case_depresion_01"],
        "rag_indexed": False,
    },
    {
        "id": "doc_alimentacion_gestante_lactancia",
        "match_filename": "Alimentacion_y_nutricion_de_la_mujer_gestante_y_la_madre_en_periodo_de_lactancia.pdf",
        "title": "Alimentación y Nutrición de la Mujer Gestante y en Periodo de Lactancia",
        "subtitle": "Requerimientos nutricionales, suplementación con hierro/ácido fólico y lactancia materna exclusiva.",
        "level": 1,
        "area": "Salud Pública y Bioética",
        "year": 2014,
        "cie10_codes": ["Z34", "Z39.1"],
        "competencies": ["Nutrición clínica básica", "Lactancia materna", "Suplementación prenatal"],
        "related_case_ids": ["case_anemia_embarazo_01"],
        "rag_indexed": True,
    },
    {
        "id": "doc_supervision_adolescentes_2014",
        "match_filename": "gpc_supervision_Salud_de_Adolescentes_2014.pdf",
        "title": "Supervisión de la Salud de Adolescentes (GPC Ecuador)",
        "subtitle": "Evaluación integral biopsicosocial, estadios de Tanner y prevención de riesgos en adolescencia.",
        "level": 1,
        "area": "Salud Pública y Bioética",
        "year": 2014,
        "cie10_codes": ["Z00.3"],
        "competencies": ["Atención primaria adolescente", "Entrevista clínica HEADSSS", "Prevención"],
        "related_case_ids": [],
        "rag_indexed": True,
    },
    {
        "id": "doc_cuidados_paliativos_ciudadano",
        "match_filename": "gpc_de_cuidados_paliativos_para_el_ciudadano_2014.pdf",
        "title": "Guía de Cuidados Paliativos para el Ciudadano y la Familia",
        "subtitle": "Introducción a la medicina paliativa, acompañamiento familiar y comunicación compasiva.",
        "level": 1,
        "area": "Oncología y Cuidados Paliativos",
        "year": 2014,
        "cie10_codes": ["Z51.5"],
        "competencies": ["Comunicación médico-paciente", "Humanismo médico", "Atención domiciliaria"],
        "related_case_ids": [],
        "rag_indexed": True,
    },
    {
        "id": "doc_gpc_caries_msp",
        "match_filename": "Caries.pdf",
        "title": "Caries Dental — Prevención, Diagnóstico y Tratamiento (GPC Ecuador)",
        "subtitle": "Promoción de salud bucal, fluoruración y abordaje preventivo en primer nivel de atención.",
        "level": 1,
        "area": "Odontología y Estomatología",
        "year": 2015,
        "cie10_codes": ["K02"],
        "competencies": ["Salud oral preventiva", "Examen estomatológico básico"],
        "related_case_ids": [],
        "rag_indexed": True,
    },
    {
        "id": "doc_tratamiento_odontologico_2016",
        "match_filename": "Tratamiento-odontologico.pdf",
        "title": "Tratamiento Odontológico en Embarazadas (GPC Ecuador)",
        "subtitle": "Seguridad farmacológica y procedimientos odontológicos seguros durante la gestación.",
        "level": 1,
        "area": "Odontología y Estomatología",
        "year": 2016,
        "cie10_codes": ["K02", "K05", "O99.6"],
        "competencies": ["Atención integral a gestantes", "Prevención de focos sépticos"],
        "related_case_ids": [],
        "rag_indexed": True,
    },
    # =========================================================================
    # NIVEL 2 — CICLO PRECLÍNICO Y SEMIOLOGÍA (4.º – 6.º Semestre)
    # =========================================================================
    {
        "id": "doc_normativa_cnmb_2026",
        "match_filename": "Normativa_Uso_Medicamentos_CNMB_MSP_2026.pdf",
        "title": "Procedimiento Normativo del Cuadro Nacional de Medicamentos Básicos (CNMB)",
        "subtitle": "Prescripción racional en Ecuador y criterios de autorización de medicamentos fuera del CNMB.",
        "level": 2,
        "area": "Salud Pública y Bioética",
        "year": 2026,
        "cie10_codes": [],
        "competencies": ["Farmacología normativa CNMB", "Uso racional de medicamentos"],
        "related_case_ids": [],
        "rag_indexed": False,
    },
    {
        "id": "doc_gpc_control_prenatal",
        "match_filename": "Guia Control Prenatal.pdf",
        "title": "Control Prenatal (GPC Ecuador)",
        "subtitle": "Calendario de controles, tamizajes serológicos, cálculo de edad gestacional y signos de alarma.",
        "level": 2,
        "area": "Ginecología y Obstetricia",
        "year": 2015,
        "cie10_codes": ["Z34", "Z35"],
        "competencies": ["Semiología obstétrica", "Tamizaje prenatal", "Detección temprana de riesgo"],
        "related_case_ids": ["case_anemia_embarazo_01", "case_ivu_embarazo_01"],
        "rag_indexed": True,
    },
    {
        "id": "doc_gpc_anemia_embarazo",
        "match_filename": "Diagnostico_y_tratamiento_de_la_anemia_en_el_embarazo.pdf",
        "title": "Diagnóstico y Tratamiento de la Anemia en el Embarazo (GPC Ecuador)",
        "subtitle": "Valores ajustados por altitud en Ecuador, diagnóstico ferropénico y reposición oral/parenteral.",
        "level": 2,
        "area": "Ginecología y Obstetricia",
        "year": 2014,
        "cie10_codes": ["O99.0", "D50"],
        "competencies": ["Interpretación de biometría hemática", "Ajuste de Hb por altitud", "Terapia marcial"],
        "related_case_ids": ["case_anemia_embarazo_01"],
        "rag_indexed": True,
    },
    {
        "id": "doc_gpc_ivu_embarazo",
        "match_filename": "GPC_Infeccion_vias_urinarias_embarazo_MSP.pdf",
        "title": "Infección de Vías Urinarias en el Embarazo (GPC Ecuador)",
        "subtitle": "Bacteriuria asintomática, cistitis aguda y antibioticoterapia segura en gestación (nitrofurantoína/fosfomicina).",
        "level": 2,
        "area": "Ginecología y Obstetricia",
        "year": 2013,
        "cie10_codes": ["O23.4", "N39.0"],
        "competencies": ["Interpretación de EMO y urocultivo", "Antibioticoterapia en embarazo"],
        "related_case_ids": ["case_ivu_embarazo_01"],
        "rag_indexed": True,
    },
    {
        "id": "doc_gpc_infeccion_vaginal_obstetrica",
        "match_filename": "GPC_Infeccion_vaginal_obstetrica_2014.pdf",
        "title": "Diagnóstico y Tratamiento de la Infección Vaginal en Obstetricia (GPC Ecuador)",
        "subtitle": "Vaginosis bacteriana, candidiasis y tricomoniasis en gestantes y prevención de parto pretérmino.",
        "level": 2,
        "area": "Ginecología y Obstetricia",
        "year": 2014,
        "cie10_codes": ["O23.5", "N76"],
        "competencies": ["Criterios de Amsel", "Manejo sindrómico vaginal"],
        "related_case_ids": [],
        "rag_indexed": True,
    },
    {
        "id": "doc_gpc_hta_2019",
        "match_filename": "gpc_hta192019.pdf",
        "title": "Hipertensión Arterial Primaria (GPC Ecuador 2019)",
        "subtitle": "Estratificación de riesgo cardiovascular, toma técnica de PA y terapia antihipertensiva escalonada.",
        "level": 2,
        "area": "Medicina Interna y Cardiometabólica",
        "year": 2019,
        "cie10_codes": ["I10", "I11"],
        "competencies": ["Semiología cardiovascular", "Estratificación de riesgo CV", "Terapia IECA/ARA-II/BCC"],
        "related_case_ids": ["case_hta_01"],
        "rag_indexed": True,
    },
    {
        "id": "doc_gpc_dm2_2017",
        "match_filename": "GPC_Diabetes_Mellitus_Tipo_2_2017.pdf",
        "title": "Diabetes Mellitus Tipo 2 (GPC Ecuador 2017)",
        "subtitle": "Criterios diagnósticos (HbA1c, glucemia), algoritmo de metformina/insulinización y tamizaje microvascular.",
        "level": 2,
        "area": "Medicina Interna y Cardiometabólica",
        "year": 2017,
        "cie10_codes": ["E11"],
        "competencies": ["Diagnóstico glucémico", "Terapia antidiabética", "Prevención de complicaciones"],
        "related_case_ids": ["case_dm2_01"],
        "rag_indexed": True,
    },
    {
        "id": "doc_gpc_nac_2017",
        "match_filename": "GPC_neumonía-adquirida_2017.pdf",
        "title": "Neumonía Adquirida en la Comunidad en Pacientes de 3 Meses a 15 Años (GPC Ecuador)",
        "subtitle": "Valoración de dificultad respiratoria, criterios de hospitalización y manejo antibiótico pediátrico.",
        "level": 2,
        "area": "Infectología y Neumología",
        "year": 2017,
        "cie10_codes": ["J18.9", "J15"],
        "competencies": ["Semiología respiratoria pediátrica", "Criterios de gravedad", "Radiografía de tórax"],
        "related_case_ids": ["case_nac_01"],
        "rag_indexed": True,
    },
    {
        "id": "doc_gpc_dolor_lumbar",
        "match_filename": "GUÍA-DOLOR-LUMBAR_16012017.pdf",
        "title": "Dolor Lumbar — Diagnóstico y Tratamiento (GPC Ecuador)",
        "subtitle": "Identificación de banderas rojas neurológicas, lumbalgia mecánica inespecífica y manejo conservador.",
        "level": 2,
        "area": "Medicina Interna y Cardiometabólica",
        "year": 2017,
        "cie10_codes": ["M54.5"],
        "competencies": ["Examen neurológico lumbar", "Banderas rojas", "Uso racional de imagen"],
        "related_case_ids": ["case_dolor_lumbar_01"],
        "rag_indexed": True,
    },
    {
        "id": "doc_gpc_acne_2017",
        "match_filename": "DIAGNÓSTICO-Y-TRATAMIENTO-DEL-ACNÉ_16012017.pdf",
        "title": "Diagnóstico y Tratamiento del Acné (GPC Ecuador)",
        "subtitle": "Clasificación clínica de severidad, terapia tópica escalonada y criterios de derivación dermatológica.",
        "level": 2,
        "area": "Medicina Interna y Cardiometabólica",
        "year": 2017,
        "cie10_codes": ["L70"],
        "competencies": ["Semiología dermatológica", "Terapia tópica y sistémica"],
        "related_case_ids": [],
        "rag_indexed": True,
    },
    {
        "id": "doc_gpc_depresion_adultos",
        "match_filename": "gpc_episodio_depresivo_adultos.pdf",
        "title": "Episodio Depresivo y Trastorno Depresivo Recurrente en Adultos (GPC Ecuador)",
        "subtitle": "Tamizaje clínico, evaluación estructurada de riesgo suicida, psicoterapia e ISRS en atención primaria.",
        "level": 2,
        "area": "Salud Mental y Neurología",
        "year": 2017,
        "cie10_codes": ["F32", "F33"],
        "competencies": ["Evaluación de riesgo suicida", "Psicofarmacología ISRS", "Entrevista psiquiátrica"],
        "related_case_ids": ["case_depresion_01"],
        "rag_indexed": True,
    },
    {
        "id": "doc_modelo_cetad_adultos",
        "match_filename": "Modelo_Atencion_Integral_CETAD_Adultos_MSP.pdf",
        "title": "Modelo de Atención Integral Residencial para Consumo Problemático (CETAD)",
        "subtitle": "Abordaje clínico-terapéutico interdisciplinario para trastornos por consumo de sustancias en adultos.",
        "level": 2,
        "area": "Salud Mental y Neurología",
        "year": 2016,
        "cie10_codes": ["F10", "F19"],
        "competencies": ["Salud mental y adicciones", "Intervención interdisciplinaria"],
        "related_case_ids": [],
        "rag_indexed": False,
    },
    # =========================================================================
    # NIVEL 3 — CICLO CLÍNICO Y ESPECIALIDADES (7.º – 10.º Semestre)
    # =========================================================================
    {
        "id": "doc_norma_aiepi_infancia",
        "match_filename": "Norma_AIEPI_Enfermedades_Prevalentes_Infancia_MSP.pdf",
        "title": "Norma de Atención Integral de Enfermedades Prevalentes de la Infancia (AIEPI)",
        "subtitle": "Clasificación por semáforo clínico, rehidratación, infecciones respiratorias y referencia pediátrica.",
        "level": 3,
        "area": "Pediatría y Neonatología",
        "year": 2026,
        "cie10_codes": ["J06", "A09", "E46"],
        "competencies": ["Metodología AIEPI", "Signos generales de peligro", "Manejo pediátrico integral"],
        "related_case_ids": ["case_nac_01"],
        "rag_indexed": False,
    },
    {
        "id": "doc_gpc_tuberculosis_2018",
        "match_filename": "GP_Tuberculosis-1.pdf",
        "title": "Prevención, Diagnóstico, Tratamiento y Control de la Tuberculosis (2.ª Ed. 2018)",
        "subtitle": "Sintomático respiratorio, baciloscopia/GeneXpert, esquema antifímico 2HRZE/4HR y TB drogorresistente.",
        "level": 3,
        "area": "Infectología y Neumología",
        "year": 2018,
        "cie10_codes": ["A15", "A16"],
        "competencies": ["Diagnóstico microbiológico TB", "Esquemas antifímicos DOT", "Control epidemiológico"],
        "related_case_ids": ["case_tb_01"],
        "rag_indexed": True,
    },
    {
        "id": "doc_gpc_vih_2019",
        "match_filename": "gpc_VIH_acuerdo_ministerial05-07-2019.pdf",
        "title": "Prevención, Diagnóstico y Tratamiento de la Infección por VIH (GPC Ecuador 2019)",
        "subtitle": "Algoritmo diagnóstico rápido, inicio oportuno de TARV, profilaxis de oportunistas y transmisión materno-infantil.",
        "level": 3,
        "area": "Infectología y Neumología",
        "year": 2019,
        "cie10_codes": ["B20", "B24"],
        "competencies": ["Algoritmo diagnóstico VIH", "Terapia antirretroviral (TARV)", "Profilaxis oportunistas"],
        "related_case_ids": ["case_vih_01"],
        "rag_indexed": True,
    },
    {
        "id": "doc_gpc_erc_2018",
        "match_filename": "guia_prevencion_diagnostico_tratamiento_enfermedad_renal_cronica_2018.pdf",
        "title": "Prevención, Diagnóstico y Tratamiento de la Enfermedad Renal Crónica (GPC Ecuador)",
        "subtitle": "Estadificación KDIGO (TFG y albuminuria), nefroprotección y criterios de referencia a nefrología.",
        "level": 3,
        "area": "Medicina Interna y Cardiometabólica",
        "year": 2018,
        "cie10_codes": ["N18"],
        "competencies": ["Cálculo TFG CKD-EPI", "Estadificación KDIGO", "Nefroprotección"],
        "related_case_ids": ["case_erc_01"],
        "rag_indexed": True,
    },
    {
        "id": "doc_gpc_artritis_reumatoide",
        "match_filename": "GPC_Artitis_Reumatoide.pdf",
        "title": "Artritis Reumatoide — Diagnóstico y Tratamiento (GPC Ecuador)",
        "subtitle": "Criterios ACR/EULAR, ventana de oportunidad terapéutica con FARME (metotrexato) y biológicos.",
        "level": 3,
        "area": "Medicina Interna y Cardiometabólica",
        "year": 2017,
        "cie10_codes": ["M05", "M06"],
        "competencies": ["Criterios ACR/EULAR", "Inmunología reumatológica", "FARME sintéticos y biológicos"],
        "related_case_ids": ["case_artritis_01"],
        "rag_indexed": True,
    },
    {
        "id": "doc_gpc_diabetes_embarazo_2014",
        "match_filename": "GPC_Diabetes_en_el_embarazo_2014.pdf",
        "title": "Diagnóstico y Tratamiento de la Diabetes en el Embarazo (GPC Ecuador)",
        "subtitle": "Tamizaje de diabetes gestacional (PTOG 75g), metas glucémicas estrictas e insulinoterapia obstétrica.",
        "level": 3,
        "area": "Ginecología y Obstetricia",
        "year": 2014,
        "cie10_codes": ["O24.4", "O24.9"],
        "competencies": ["Tamizaje PTOG", "Control metabólico obstétrico", "Prevención de macrosomía"],
        "related_case_ids": [],
        "rag_indexed": True,
    },
    {
        "id": "doc_gpc_parto_posparto",
        "match_filename": "GPC_Atencion_del_trabajo_parto_posparto_y_parto_inmediato.pdf",
        "title": "Atención del Trabajo de Parto, Parto y Posparto Inmediato (GPC Ecuador)",
        "subtitle": "Partograma, manejo activo del tercer periodo (MATEP), apego precoz y pinzamiento oportuno del cordón.",
        "level": 3,
        "area": "Ginecología y Obstetricia",
        "year": 2015,
        "cie10_codes": ["O80"],
        "competencies": ["Interpretación de partograma", "Protocolo MATEP", "Parto intercultural"],
        "related_case_ids": ["case_hemorragia_01"],
        "rag_indexed": True,
    },
    {
        "id": "doc_gpc_parto_cesarea",
        "match_filename": "GPC_atencion_parto_por_cesarea_2015.pdf",
        "title": "Atención del Parto por Cesárea (GPC Ecuador)",
        "subtitle": "Indicaciones absolutas y relativas, profilaxis antibiótica prequirúrgica y manejo posoperatorio.",
        "level": 3,
        "area": "Ginecología y Obstetricia",
        "year": 2015,
        "cie10_codes": ["O82"],
        "competencies": ["Indicaciones de cesárea", "Profilaxis quirúrgica obstétrica"],
        "related_case_ids": [],
        "rag_indexed": True,
    },
    {
        "id": "doc_gpc_aborto_espontaneo",
        "match_filename": "gpc_guia_aborto_espontaneo_incompleto_19_feb_2014.pdf",
        "title": "Diagnóstico y Tratamiento del Aborto Espontáneo, Incompleto, Diferido y Recurrente",
        "subtitle": "Manejo farmacológico con misoprostol, AMEU y prevención de complicaciones hemorrágicas o sépticas.",
        "level": 3,
        "area": "Ginecología y Obstetricia",
        "year": 2014,
        "cie10_codes": ["O03", "O02.1"],
        "competencies": ["Hemorragia de primer trimestre", "AMEU y manejo farmacológico"],
        "related_case_ids": ["case_aborto_01"],
        "rag_indexed": True,
    },
    {
        "id": "doc_gpc_aborto_terapeutico",
        "match_filename": "Aborto-terapéutico.pdf",
        "title": "Atención del Aborto Terapéutico (GPC Ecuador)",
        "subtitle": "Marco normativo, evaluación clínica multidisciplinaria y procedimientos seguros estandarizados.",
        "level": 3,
        "area": "Ginecología y Obstetricia",
        "year": 2015,
        "cie10_codes": ["O04"],
        "competencies": ["Protocolo clínico obstétrico", "Marco normativo sanitario"],
        "related_case_ids": [],
        "rag_indexed": True,
    },
    {
        "id": "doc_gpc_rpm_2015",
        "match_filename": "GPC_ruptura_prematura_de_membranas_2015.pdf",
        "title": "Ruptura Prematura de Membranas Pretérmino (GPC Ecuador)",
        "subtitle": "Diagnóstico clínico, maduración pulmonar fetal con corticoides, neuroprotección y profilaxis antibiótica.",
        "level": 3,
        "area": "Ginecología y Obstetricia",
        "year": 2015,
        "cie10_codes": ["O42"],
        "competencies": ["Manejo de RPM pretérmino", "Maduración pulmonar fetal", "Prevención de corioamnionitis"],
        "related_case_ids": ["case_rpm_01"],
        "rag_indexed": True,
    },
    {
        "id": "doc_gpc_hipotiroidismo_congenito",
        "match_filename": "Hipotiroidismo-congénito.pdf",
        "title": "Diagnóstico y Tratamiento del Hipotiroidismo Congénito (GPC Ecuador)",
        "subtitle": "Tamizaje metabólico neonatal (TSH), confirmación diagnóstica e inicio temprano de levotiroxina.",
        "level": 3,
        "area": "Pediatría y Neonatología",
        "year": 2015,
        "cie10_codes": ["E03.1"],
        "competencies": ["Tamizaje metabólico neonatal", "Endocrinología pediátrica"],
        "related_case_ids": [],
        "rag_indexed": True,
    },
    {
        "id": "doc_gpc_aplv",
        "match_filename": "Alergia-a-la-proteína-d-ela-leche-de-vaca.pdf",
        "title": "Alergia a la Proteína de la Leche de Vaca (APLV) en Pediatría (GPC Ecuador)",
        "subtitle": "Diagnóstico clínico por eliminación/provocación y manejo nutricional en lactantes.",
        "level": 3,
        "area": "Pediatría y Neonatología",
        "year": 2017,
        "cie10_codes": ["K52.2", "L27.2"],
        "competencies": ["Alergología pediátrica", "Fórmulas hipoalergénicas"],
        "related_case_ids": [],
        "rag_indexed": True,
    },
    {
        "id": "doc_gpc_tea_2017",
        "match_filename": "GPC_trastornos_del_espectro_autista_2017-1.pdf",
        "title": "Trastornos del Espectro Autista en Niños y Adolescentes (GPC Ecuador)",
        "subtitle": "Signos tempranos de alerta (M-CHAT), evaluación interdisciplinaria e intervención psicoeducativa.",
        "level": 3,
        "area": "Salud Mental y Neurología",
        "year": 2017,
        "cie10_codes": ["F84.0"],
        "competencies": ["Neurodesarrollo pediátrico", "Tamizaje M-CHAT"],
        "related_case_ids": [],
        "rag_indexed": True,
    },
    {
        "id": "doc_gpc_trauma_dental",
        "match_filename": "TRAUMA-DENTAL.pdf",
        "title": "Trauma Dental — Diagnóstico y Manejo de Urgencia (GPC Ecuador)",
        "subtitle": "Conducta inmediata ante avulsión, luxación y fracturas dentoalveolares en urgencias.",
        "level": 3,
        "area": "Odontología y Estomatología",
        "year": 2017,
        "cie10_codes": ["S02.5"],
        "competencies": ["Urgencias estomatológicas", "Reimplante dental"],
        "related_case_ids": [],
        "rag_indexed": True,
    },
    # =========================================================================
    # NIVEL 4 — INTERNADO ROTATIVO Y PREPARACIÓN CACES (11.º – 12.º Semestre)
    # =========================================================================
    {
        "id": "doc_gpc_trastornos_hipertensivos_embarazo",
        "match_filename": "MSP_Trastornos-hipertensivos-del-embarazo-con-portada-3.pdf",
        "title": "Trastornos Hipertensivos del Embarazo — Preeclampsia y Eclampsia (GPC Ecuador)",
        "subtitle": "Criterios de severidad, Clave Azul, sulfato de magnesio (esquema Zuspan), antihipertensivos y síndrome HELLP.",
        "level": 4,
        "area": "Ginecología y Obstetricia",
        "year": 2016,
        "cie10_codes": ["O14", "O15"],
        "competencies": ["Clave Azul Obstétrica", "Sulfato de magnesio", "Criterios de severidad CACES"],
        "related_case_ids": ["case_preeclampsia_01"],
        "rag_indexed": True,
    },
    {
        "id": "doc_gpc_hemorragia_postparto",
        "match_filename": "Guía-de-hemorragia-postparto.pdf",
        "title": "Prevención, Diagnóstico y Tratamiento de la Hemorragia Posparto (GPC Ecuador)",
        "subtitle": "Clave Roja Obstétrica, regla de las 4T, uterotónicos, balón de Bakri y reanimación hemostática.",
        "level": 4,
        "area": "Ginecología y Obstetricia",
        "year": 2013,
        "cie10_codes": ["O72"],
        "competencies": ["Clave Roja Obstétrica", "Regla de las 4T", "Manejo de choque hipovolémico"],
        "related_case_ids": ["case_hemorragia_01"],
        "rag_indexed": True,
    },
    {
        "id": "doc_gpc_anomalias_placentarias",
        "match_filename": "GPC_anomalias_de_insercion_placentaria_2017.pdf",
        "title": "Anomalías de Inserción Placentaria y Vasos Sanguíneos Fetales (GPC Ecuador)",
        "subtitle": "Placenta previa, espectro de acretismo placentario y vasa previa: planificación quirúrgica de alto riesgo.",
        "level": 4,
        "area": "Ginecología y Obstetricia",
        "year": 2017,
        "cie10_codes": ["O44", "O43.2"],
        "competencies": ["Obstetricia de alto riesgo", "Diagnóstico ecográfico placentario"],
        "related_case_ids": [],
        "rag_indexed": True,
    },
    {
        "id": "doc_gpc_sepsis_neonatal",
        "match_filename": "GPC-Sepsis-neonatal.pdf",
        "title": "Sepsis Neonatal Temprana y Tardía (GPC Ecuador)",
        "subtitle": "Factores de riesgo maternos, hemocultivos, antibioticoterapia empírica (ampicilina + gentamicina) y soporte UCIN.",
        "level": 4,
        "area": "Pediatría y Neonatología",
        "year": 2015,
        "cie10_codes": ["P36"],
        "competencies": ["Neonatología crítica", "Antibioticoterapia empírica neonatal"],
        "related_case_ids": ["case_sepsis_neonatal_01"],
        "rag_indexed": True,
    },
    {
        "id": "doc_gpc_rn_dificultad_respiratoria",
        "match_filename": "GPC-RECIEN-NACIDO-CON-DIFICULTAD-PARA-RESPIRAR.pdf",
        "title": "Recién Nacido con Dificultad para Respirar (GPC Ecuador)",
        "subtitle": "Escala de Silverman-Andersen, CPAP nasal, surfactante exógeno y diagnóstico diferencial de SDR neonatal.",
        "level": 4,
        "area": "Pediatría y Neonatología",
        "year": 2016,
        "cie10_codes": ["P22"],
        "competencies": ["Escala Silverman-Andersen", "Soporte ventilatorio neonatal", "Surfactante pulmonar"],
        "related_case_ids": ["case_rn_distres_01"],
        "rag_indexed": True,
    },
    {
        "id": "doc_gpc_rn_prematuro",
        "match_filename": "GPC-Recén-nacido-prematuro.pdf",
        "title": "Recién Nacido Prematuro — Cuidados Integrales (GPC Ecuador)",
        "subtitle": "Termorregulación, método madre canguro, nutrición parenteral y prevención de retinopatía/hemorragia intraventricular.",
        "level": 4,
        "area": "Pediatría y Neonatología",
        "year": 2015,
        "cie10_codes": ["P07"],
        "competencies": ["Cuidados intensivos neonatales", "Prevención de morbilidad en prematuro"],
        "related_case_ids": ["case_rn_distres_01"],
        "rag_indexed": True,
    },
    {
        "id": "doc_gpc_ehirn_2019",
        "match_filename": "gpc_ehirn2019.pdf",
        "title": "Encefalopatía Hipóxico-Isquémica del Recién Nacido (EHI-RN) (GPC Ecuador 2019)",
        "subtitle": "Clasificación de Sarnat modificada, criterios de hipotermia terapéutica (<6 horas) y neuroprotección neonatal.",
        "level": 4,
        "area": "Pediatría y Neonatología",
        "year": 2019,
        "cie10_codes": ["P91.6"],
        "competencies": ["Escala de Sarnat", "Hipotermia terapéutica", "Reanimación neonatal"],
        "related_case_ids": ["case_ehirn_01"],
        "rag_indexed": True,
    },
    {
        "id": "doc_gpc_linfoma_hodgkin",
        "match_filename": "linfoma_hodgkin.pdf",
        "title": "Linfoma de Hodgkin — Diagnóstico y Tratamiento (GPC Ecuador)",
        "subtitle": "Estadificación Ann Arbor, biopsia excisional ganglionar y protocolos de quimioterapia combinada.",
        "level": 4,
        "area": "Oncología y Cuidados Paliativos",
        "year": 2017,
        "cie10_codes": ["C81"],
        "competencies": ["Hemato-oncología clínica", "Estadificación oncológica"],
        "related_case_ids": [],
        "rag_indexed": True,
    },
    {
        "id": "doc_gpc_dolor_oncologico",
        "match_filename": "gpc_dolor_oncológico.pdf",
        "title": "Manejo del Dolor Oncológico en Adultos (GPC Ecuador)",
        "subtitle": "Escalera analgésica OMS, titulación y rotación de opioides mayores y manejo de efectos adversos.",
        "level": 4,
        "area": "Oncología y Cuidados Paliativos",
        "year": 2017,
        "cie10_codes": ["G89.3"],
        "competencies": ["Titulación de opioides", "Analgesia multimodal oncológica"],
        "related_case_ids": [],
        "rag_indexed": True,
    },
    {
        "id": "doc_gpc_cuidados_paliativos_completa",
        "match_filename": "gpc_cuidados_paliativos_completa_2014.pdf",
        "title": "Cuidados Paliativos — Guía de Práctica Clínica Completa (GPC Ecuador)",
        "subtitle": "Control sintomático avanzado, sedación paliativa, vía subcutánea y atención al final de la vida.",
        "level": 4,
        "area": "Oncología y Cuidados Paliativos",
        "year": 2014,
        "cie10_codes": ["Z51.5"],
        "competencies": ["Control sintomático avanzado", "Sedación paliativa", "Ética al final de la vida"],
        "related_case_ids": [],
        "rag_indexed": True,
    },
    {
        "id": "doc_gpc_hemofilia_congenita",
        "match_filename": "MSP_Guía_hemofilia-congénita_230117_D-3-1.pdf",
        "title": "Hemofilia Congénita — Diagnóstico y Tratamiento (GPC Ecuador)",
        "subtitle": "Dosificación de factores VIII/IX, profilaxis de hemartrosis y manejo de emergencias hemorrágicas.",
        "level": 4,
        "area": "Enfermedades Raras y Hematología",
        "year": 2017,
        "cie10_codes": ["D66", "D67"],
        "competencies": ["Coagulopatías hereditarias", "Terapia sustitutiva de factores"],
        "related_case_ids": [],
        "rag_indexed": True,
    },
    {
        "id": "doc_gpc_fibrosis_quistica",
        "match_filename": "Guía-fibrosis-quística.pdf",
        "title": "Fibrosis Quística — Diagnóstico y Tratamiento (GPC Ecuador)",
        "subtitle": "Test del sudor, manejo de exacerbaciones respiratorias, enzimas pancreáticas y soporte multidisciplinario.",
        "level": 4,
        "area": "Enfermedades Raras y Hematología",
        "year": 2013,
        "cie10_codes": ["E84"],
        "competencies": ["Enfermedades genéticas respiratorias", "Soporte nutricional pancreático"],
        "related_case_ids": [],
        "rag_indexed": True,
    },
    {
        "id": "doc_gpc_fenilcetonuria",
        "match_filename": "Guía-de-fenilcetonuria.pdf",
        "title": "Fenilcetonuria — Diagnóstico y Tratamiento Nutricional (GPC Ecuador)",
        "subtitle": "Tamizaje metabólico neonatal, restricción dietética de fenilalanina y seguimiento neurocognitivo.",
        "level": 4,
        "area": "Enfermedades Raras y Hematología",
        "year": 2013,
        "cie10_codes": ["E70.0"],
        "competencies": ["Errores innatos del metabolismo", "Tamizaje neonatal"],
        "related_case_ids": [],
        "rag_indexed": True,
    },
    {
        "id": "doc_gpc_enfermedad_gaucher",
        "match_filename": "Guia-de-gaucher.pdf",
        "title": "Enfermedad de Gaucher — Diagnóstico y Terapia de Reemplazo Enzimático",
        "subtitle": "Sospecha clínica por visceromegalia/citopenias, confirmación enzimática y seguimiento especializado.",
        "level": 4,
        "area": "Enfermedades Raras y Hematología",
        "year": 2014,
        "cie10_codes": ["E75.2"],
        "competencies": ["Enfermedades lisosomales", "Terapia de reemplazo enzimático"],
        "related_case_ids": [],
        "rag_indexed": True,
    },
]


def _norm(name: str) -> str:
    s = unicodedata.normalize("NFKD", name)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", s.strip().lower())


def build_catalog() -> Dict[str, Any]:
    disk_index: Dict[str, Path] = {}
    for dp, _, fns in os.walk(RAW_PDFS_DIR):
        for fn in fns:
            if fn.lower().endswith(".pdf"):
                p = Path(dp) / fn
                disk_index[_norm(fn)] = p

    semester_map = {lvl["level"]: lvl["semester_range"] for lvl in LEVEL_DEFINITIONS}
    level_name_map = {lvl["level"]: lvl["name"] for lvl in LEVEL_DEFINITIONS}

    documents: List[Dict[str, Any]] = []
    missing: List[str] = []

    for item in CURATED_DOCS:
        key = _norm(item["match_filename"])
        pdf_path = disk_index.get(key)
        if not pdf_path or not pdf_path.exists():
            missing.append(item["match_filename"])
            continue

        rel_path = pdf_path.relative_to(RAW_PDFS_DIR).as_posix()
        size_mb = round(pdf_path.stat().st_size / (1024 * 1024), 2)
        with pymupdf.open(pdf_path) as doc:
            pages = len(doc)

        documents.append(
            {
                "id": item["id"],
                "title": item["title"],
                "subtitle": item["subtitle"],
                "filename": pdf_path.name,
                "relative_path": rel_path,
                "level": item["level"],
                "level_name": level_name_map[item["level"]],
                "semester_range": semester_map[item["level"]],
                "area": item["area"],
                "issuer": "Ministerio de Salud Pública del Ecuador (MSP)",
                "country": "Ecuador",
                "year": item["year"],
                "pages": pages,
                "size_mb": size_mb,
                "cie10_codes": item["cie10_codes"],
                "competencies": item["competencies"],
                "related_case_ids": item["related_case_ids"],
                "rag_indexed": item["rag_indexed"],
            }
        )

    if missing:
        raise RuntimeError(f"PDFs faltantes en disco: {missing}")

    documents.sort(key=lambda d: (d["level"], d["area"], d["title"]))

    catalog = {
        "schema_version": "1.0.0",
        "country": "Ecuador",
        "issuer_authority": "Ministerio de Salud Pública del Ecuador (MSP)",
        "total_documents": len(documents),
        "total_pages": sum(d["pages"] for d in documents),
        "levels": LEVEL_DEFINITIONS,
        "documents": documents,
    }

    OUTPUT_CATALOG.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_CATALOG, "w", encoding="utf-8") as f:
        json.dump(catalog, f, indent=2, ensure_ascii=False)

    print(f"[OK] Catálogo curricular generado: {OUTPUT_CATALOG}")
    print(f"     Total documentos oficiales verificados: {catalog['total_documents']} ({catalog['total_pages']:,} páginas)")
    for lvl in LEVEL_DEFINITIONS:
        cnt = sum(1 for d in documents if d["level"] == lvl["level"])
        pgs = sum(d["pages"] for d in documents if d["level"] == lvl["level"])
        print(f"     - Nivel {lvl['level']} ({lvl['semester_range']}): {cnt:2d} documentos | {pgs:4d} páginas")
    return catalog


if __name__ == "__main__":
    build_catalog()
