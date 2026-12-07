# Catálogo de Scripts Operativos y Científicos (Ateneo+)

Este directorio agrupa las utilidades activas de MLOps (`v4`), construcción de datasets, aprovisionamiento, auditoría científica y mantenimiento de base de datos de la plataforma **Ateneo+**.

---

## 1. Clasificación por Dominio Operativo

```text
scripts/
├── [MLOps v4 y Entrenamiento GPU (NVIDIA A100)]
│   ├── build_dataset_v4.py                # Generación reproducible del dataset v4 (2,465 tripletas, SHA-256)
│   ├── colab_train_and_eval_v4.py         # Fine-tuning MNRL BGE-M3 v4, benchmark ciego (5 arquitecturas) y ChromaDB v4
│   ├── finalize_v4_release.py             # Integración post-A100: tablas LaTeX, catálogo 51/51 y benchmarks
│   ├── setup_mlops_artifacts.py           # Aprovisionamiento automático de pesos v4 y ChromaDB v4
│   └── upload_to_huggingface.py           # Publicación de ateneo-bge-m3-ecuador-v4 y ateneo-chroma-v4 en HF Hub
│
├── [Biblioteca Curricular y Publicación Científica]
│   ├── build_library_catalog.py           # Generación de backend/data/library_catalog.json (51 documentos MSP)
│   └── generate_paper_tables_pdf.py       # Compilación del compendio PDF oficial (Tablas LaTeX + Figuras)
│
├── [Auditoría y Diagnóstico]
│   ├── audit_cases_against_chroma.py      # Verificación de correspondencia entre casos clínicos y ChromaDB
│   ├── audit_scientific_rag.py            # Auditoría científica del pipeline RAG híbrido
│   └── check_gemini_models.py             # Diagnóstico de modelos activos, cuotas y latencias en Gemini API
│
└── [Persistencia y Migraciones]
    └── migrate_history_to_ateneo_clinical.py # Verificación de base relacional normalizada ateneo_clinical.db
```

---

## 2. Comandos Principales

### 2.1 Aprovisionamiento MLOps (`v4`)
```bash
python scripts/setup_mlops_artifacts.py --version v4
```

### 2.2 Publicación en Hugging Face Hub (`doiceladev`)
Requiere token con permisos de escritura en la variable de entorno `HF_TOKEN` o mediante `--token`:
```bash
python scripts/upload_to_huggingface.py --username doiceladev --version v4
```

### 2.3 Generación del Compendio Científico en PDF
Compila las tablas LaTeX (`../docs/1_tablas_latex/`) y figuras (`../docs/2_figuras_300dpi/`) en `../docs/4_pdf_compilado/COMPENDIO_TABLAS_Y_FIGURAS_PAPER.pdf`:
```bash
python scripts/generate_paper_tables_pdf.py
```

### 2.4 Auditoría de Casos Clínicos frente a ChromaDB (`gpc_msp_v4`)
```bash
python scripts/audit_cases_against_chroma.py
```

### 2.5 Diagnóstico de Modelos Gemini API
```bash
python scripts/check_gemini_models.py
```
