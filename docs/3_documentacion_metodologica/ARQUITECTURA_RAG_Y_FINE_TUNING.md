# Arquitectura RAG Híbrida (BGE-M3 + BM25 + RRF) — Ateneo+ v1.0.0

## 1. Introducción y Marco Metodológico de Arquitectura

El sistema **Ateneo+ (v1.0.0)** implementa una arquitectura de Recuperación Aumentada por Generación (RAG) híbrida de recuperación densa y léxica acoplada a un modelo recuperador supervisado mediante Fine-Tuning y un modelo de lenguaje multimodal estructurado. Su objetivo es evaluar formativa y cuantitativamente el razonamiento clínico (diagnóstico, terapéutico, preventivo y de seguimiento) contrastándolo estrictamente contra el cuerpo de las Guías de Práctica Clínica (GPC) oficiales del Ministerio de Salud Pública (MSP) del Ecuador.

```text
                               ETAPA 1: RECUPERACIÓN HÍBRIDA RRF (BGE-M3 + BM25)
┌─────────────────────────┐     ┌───────────────────────────┐     ┌───────────────────────────┐
│ 52 Docs (MSP Ecuador)   │ ──► │ Extracción & Tablas MD    │ ──► │ Embeddings Densos BGE-M3  │
│ (GPCs, AIEPI, CNMB)     │     │ (PyMuPDF + chunker)       │     │ (1024 dims - Fine-Tuned)  │
└─────────────────────────┘     └───────────────────────────┘     └─────────────┬─────────────┘
                                                                                │
                                                                                ▼
┌─────────────────────────┐     ┌───────────────────────────┐     ┌───────────────────────────┐
│ Razonamiento Estudiante │ ──► │ Consulta Híbrida (RRF)    │ ──► │ ChromaDB v4 + Sparse BM25 │
│ (Texto o Voz es-EC)     │     │ Rank Fusion: k=60         │     │ (9,082 fragmentos normat.)│
└─────────────────────────┘     └───────────────────────────┘     └─────────────┬─────────────┘
                                                                                │
                                                                                ▼
                               ETAPA 2: FUSIÓN MULTIMODAL SIMULTÁNEA │ Fragmento Top-1 RRF
                                                                                │
┌─────────────────────────┐     ┌───────────────────────────┐                  │
│ ECG + Rx + Labs + Foto  │ ──► │ Prompt Builder Multimodal │ ◄────────────────┘
│ (N estudios simultáneos)│     │ (prompt_builder.py)        │
└─────────────────────────┘     └─────────────┬─────────────┘
                                              │ List[Part.from_bytes] + prompt
                                              ▼
                                ┌───────────────────────────┐
                                │ Evaluador Gemini API      │
                                │ (1 request multimodal)    │
                                │ response_mime_type: JSON  │
                                └─────────────┬─────────────┘
                                              │
                                              ▼
                                ┌───────────────────────────┐     ┌───────────────────────────┐
                                │ Validador Pydantic        │ ──► │ SQLite + PDF Institucional │
                                │ (EvaluationResult)        │     │ (ReportLab + SHA-256)     │
                                └─────────────┬─────────────┘     └───────────────────────────┘
                                              │
                                              ▼
                                ┌───────────────────────────┐
                                │ FeedbackCard + Radar      │
                                │ (4 ejes clínicos)         │
                                └───────────────────────────┘
```

---

## 2. Motor de Búsqueda Híbrida y Reciprocal Rank Fusion (RRF) ([../../backend/rag/retriever.py](../../backend/rag/retriever.py))

Para superar las limitaciones del suavizado semántico en términos médicos exactos (fármacos, dosis como *"500 mg"* o acrónimos como *"CURB-65"*), Ateneo implementa **Reciprocal Rank Fusion**:

### 2.1 Búsqueda Densa (Dense Vector Search)
* **Backbone:** Modelo denso supervisado `ateneo-bge-m3-ecuador-v4` re-entrenado en GPU `NVIDIA A100-SXM4-40GB` mediante pérdida MNRL ($\tau=0.02$, `bf16`, `batch_size=32`, `max_seq_length=512`, 5 épocas) sobre el banco `v4` de 2,465 tripletas únicas (1,719 train / 365 val / 381 test ciego) del MSP Ecuador (1,024 dimensiones latentes, métrica coseno), con autodetección descendente `v4 -> v3 -> v2 -> BAAI/bge-m3`.
* **Persistencia Vectorial (ChromaDB v4):** Colección persistente `gpc_msp_v4` ubicada en `backend/data/chroma_db_v4/` (`chromadb 0.6.3`) con índice HNSW optimizado (`cosine`, $M=16$, $ef=100$) y base relacional SQLite con verificación de integridad FTS5 (`PRAGMA integrity_check: ok`).
* **Proyección:** Captura la semántica clínica de **52 documentos normativos oficiales del Ecuador** (**9,082 fragmentos** indivisibles cubriendo Ciclo Básico, AIEPI, CNMB y 45+ GPCs del MSP; 51 documentos vigentes publicados en el catálogo curricular de `/library`).

### 2.2 Búsqueda Léxica Dispersa (Sparse BM25 Search)
* **Algoritmo:** `BM25Okapi` ($k_1=1.5, b=0.75$) implementado en `backend/data/extracted/bm25_index_v3.pkl` sobre los 9,082 fragmentos deduplicados (`chunks_corpus_v3.json`).
* **Tokenización Especializada:** Sensible a terminología nosológica, guiones de patologías y unidades posológicas exactas (`mg/kg/h`, `cmH2O`, acrónimos `CURB-65`, `HELLP`).
* **Función:** Recupera de forma determinista coincidencias exactas de fármacos, criterios de riesgo y dosis numéricas.

### 2.3 Algoritmo de Fusión RRF ($k=60$) y Resultados Empíricos Consolidados (v4)
Para cada documento candidato $d$ presente en los resultados densos o léxicos:
$$\text{RRF\_Score}(d) = \frac{1}{60 + \text{rank}_{\text{dense}}(d)} + \frac{1}{60 + \text{rank}_{\text{bm25}}(d)}$$

En el **Test Ciego `v4`** ($N = 381$ consultas clínicas sobre 9,082 fragmentos de 52 documentos oficiales del Ecuador, ver [tabla_pre_post_fine_tuning_bge_m3.tex](../1_tablas_latex/tabla_pre_post_fine_tuning_bge_m3.tex)):

| Arquitectura de Recuperación | Hit@1 | Hit@3 | Hit@5 | MRR@5 | NDCG@5 |
| :--- | ---: | ---: | ---: | ---: | ---: |
| BM25 Puro (Léxico) | 51.71% | 69.82% | 75.85% | 61.65% | 65.24% |
| BAAI/bge-m3 (Base sin Fine-Tuning) | 49.61% | 72.44% | 80.84% | 61.61% | 66.42% |
| Ateneo-BGE-M3 v3 (Iteración Anterior) | 68.77% | 82.94% | 88.98% | 76.33% | 79.48% |
| **Ateneo-BGE-M3 v4 (Fine-Tuned A100)** | **65.62%** | **84.51%** | **89.50%** | **75.23%** | **78.83%** |
| **Ensamble Híbrido RRF v4 (Propuesto)** | **65.88%** | **85.30%** | **91.34%** | **75.98%** | **79.84%** |

* **Significancia Estadística (Wilcoxon Signed-Rank sobre MRR@5):** `Ateneo-BGE-M3 v4` vs. `BAAI/bge-m3 Base` ($W = 1824.0$, $p = 4.54 \times 10^{-13}$); `Ensamble Híbrido RRF v4` vs. `Base` ($W = 2825.5$, $p = 2.00 \times 10^{-12}$).
* **Fidelidad Normativa (Faithfulness Score en 18 casos clínicos, [tabla_faithfulness_paper.tex](../1_tablas_latex/tabla_faithfulness_paper.tex)):** `Ateneo+ RAG Híbrido (Dense FT v4 + BM25 + RRF)` alcanza **85.2%** (`46 / 54` afirmaciones ancladas, nivel *Alto Grounding Normativo*).

### 2.4 Enrutamiento Dual Selectivo en el Estudio de Anatomía 3D (`/anatomy`)
Para evitar citas normativas forzadas en preguntas puramente anatómicas (donde el corpus MSP Ecuador es de manejo clínico-terapéutico y no un tratado descriptivo de anatomía), el tutor interactivo 3D ([service.py](../../backend/modules/anatomy/service.py)) implementa un contrato explícito `knowledge_mode` configurable desde la interfaz ([AnatomyAITutorPanel.tsx](../../frontend/src/modules/anatomy/components/AnatomyAITutorPanel.tsx)):

| Modo (`knowledge_mode`) | Comportamiento de Recuperación RAG (`gpc_msp_v4`) | Uso Pedagógico |
| :--- | :--- | :--- |
| **`auto`** *(predeterminado)* | Enrutamiento selectivo: omite el RAG en `0 ms` para anatomía/fisiología pura y consulta `ChromaDB v4` (filtrado al dominio del órgano) solo cuando la pregunta o patología activa tiene pertinencia clínica normada. | Integración vertical entre ciencia básica 3D y normativa MSP Ecuador sin ruido documental. |
| **`anatomy_only`** | Desacoplamiento total del RAG (`0` consultas a ChromaDB/BM25); el tutor opera de forma independiente con el atlas anatómico curado, el LLM y directivas 3D (`[[DIRECTIVES]]`). | Estudio libre de anatomía descriptiva, fisiología y semiología en Ciclo Básico. |
| **`gpc_rag`** | Fuerza la recuperación híbrida en `gpc_msp_v4` manteniendo el filtro estricto de dominio por órgano (`ORGAN_RELEVANT_GPC_TERMS`) para prevenir citas fuera de especialidad. | Correlación clínica explícita con las GPC oficiales del Ecuador (NAC, Tuberculosis, HTA/HVI). |

---

## 3. Extracción Estructurada de Tablas Clínicas en Markdown ([../../backend/ingestion_v2/02_extract_corpus_native.py](../../backend/ingestion_v2/02_extract_corpus_native.py))

Para preservar el 100% de la información contenida en matrices de dosis, esquemas terapéuticos y clasificaciones de severidad, el parser avanzado utiliza **`pdfplumber`**:

1. **Detección Matricial de Celdas:** Extrae las tablas de cada página y las formatea automáticamente a sintaxis Markdown:
   ```markdown
   | Parámetro Clínico | Criterio de Riesgo | Conducta MSP |
   | --- | --- | --- |
   | Presión Arterial | >= 160/110 mmHg | Sulfato de Magnesio IV |
   ```
2. **Detección Automática de Año de Edición:** Extrae el año de publicación desde la carpeta contenedora (`raw_pdfs/2019/`, `raw_pdfs/2013/`) o desde el texto oficial, persistiendo el metadato `ano_publicacion` en ChromaDB.

---

## 4. Metodología de Fine-Tuning Supervisado (MNRL)

### 4.1 Función de Pérdida Multiple Negatives Ranking Loss (MNRL)
El modelo `ateneo-bge-m3-ecuador` se ajusta mediante la pérdida de contraste:
$$\mathcal{L}_{\text{MNRL}} = -\log \frac{e^{\text{sim}(q_i, p_i^+) / \tau}}{\sum_{j=1}^{B} e^{\text{sim}(q_i, p_j^+) / \tau} + \sum_{k=1}^{B} e^{\text{sim}(q_i, n_k^-) / \tau}}$$

Donde:
* $q_i$: Consulta o caso clínico.
* $p_i^+$: Fragmento normativo positivo de la GPC del MSP.
* $n_k^-$: Negativo difícil (*Hard Negative*) de la misma especialidad o con alta similitud léxica.
* $\tau$: Temperatura de escala.

---

## 5. Integración con Visor Interactivo en Frontend ([../../frontend/src/modules/evaluation/components/PdfViewerModal.tsx](../../frontend/src/modules/evaluation/components/PdfViewerModal.tsx))

Cada cita normativa generada por el evaluador se vincula al endpoint `/api/cases/pdf-location/{guia_id}`. El frontend en React permite abrir el visor de PDF oficial con salto directo `#page={pagina}`, permitiendo la auditoría instantánea de la fuente oficial en vivo durante congresos o sesiones docentes.

---

## 6. Motor de Simulación Dinámica por Fases Clínicas Secuenciales

Para superar las limitaciones del modelo estático de pregunta y respuesta única (*Single-Turn QA*), **Ateneo+** implementa un motor de simulación clínica interactivo estructurado en tres hitos formativos con desbloqueo progresivo:

```text
┌─────────────────────────────────────────────────────────────────────────────┐
│ FASE 1: ANAMNESIS & SOSPECHA DIAGNÓSTICA PRELIMINAR                        │
│ • Entrada: Motivo de consulta, antecedentes patológicos y signos vitales.   │
│ • Evaluación RAG: Enfoque en el eje "Diagnóstico" y severidad preliminar.   │
│ • Desbloqueo: Revela los paraclínicos solicitados y pasa a la Fase 2.      │
├─────────────────────────────────────────────────────────────────────────────┤
│ FASE 2: SOLICITUD E INTERPRETACIÓN DE ESTUDIOS PARACLÍNICOS (MULTIMODAL)   │
│ • Entrada: Acceso a trazados ECG de 12 derivaciones, Rx y analítica lab.   │
│ • Evaluación RAG: Correlación cruzada multimodal de hallazgos patológicos.  │
│ • Desbloqueo: Se confirma el diagnóstico definitivo según la GPC del MSP.  │
├─────────────────────────────────────────────────────────────────────────────┤
│ FASE 3: PRESCRIPCIÓN TERAPÉUTICA DE EMERGENCIA & SEGUIMIENTO LONGITUDINAL  │
│ • Entrada: Confirmación diagnóstica y evolución del paciente.              │
│ • Evaluación RAG: Esquemas farmacológicos exactos (dosis/vía), metas de    │
│   control, criterios de alta y monitoreo en los ejes Tratamiento/Control.  │
│ • Cierre: Síntesis del Dictamen Global Consolidado (Radar 4 ejes + PDF).   │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 6.1 Componentes Técnicos del Subsistema de Simulación
* **Esquemas Pydantic (`models/schemas.py`):** `PhaseSchema` para modelar cada hito dentro del caso clínico y `PhaseEvaluationResult` para el retorno estructurado con `score_fase`, aciertos, omisiones, cita y datos de desbloqueo.
* **Constructor de Prompts Especializado (`rag/prompt_builder.py`):** `build_phase_prompt` ajusta el contexto y la directiva evaluativa según el hito activo (sin penalizar prematuramente en Fase 1 por detalles farmacológicos de Fase 3).
* **Endpoint Transaccional (`routers/evaluation.py`):** `POST /api/evaluate/phase` recibe el estado de la fase actual, acumula el historial previo y procesa el request multimodal.
* **Experiencia de Usuario en Frontend (`frontend/src/modules/evaluation/`):**
  * `SimulationStepper.tsx`: Componente de navegación de pasos con estados visuales (Activo, Completado con score, Bloqueado).
  * `PhaseFeedbackCard.tsx`: Panel de retroalimentación inmediata post-fase con cita textual de la GPC y botón de avance.
  * Al culminar la Fase 3, `CaseSolve.tsx` consolida los resultados de los tres hitos en un único `EvaluationResult` maestro, alimentando el `SkillRadarChart.tsx` y habilitando la descarga del dictamen PDF oficial.

---

## 7. Motor de Currículo Adaptativo (KST + BKT + ZDP)

Para la transición del sistema de plataforma *reactiva* (el estudiante elige casos al azar) a *proactiva* (la IA selecciona el camino óptimo de aprendizaje), **Ateneo+** incorpora un **Intelligent Tutoring System (ITS)** basado en tres pilares teóricos.

### 7.1 Componentes de Implementación (`backend/adaptive/`)

* **[`knowledge_space.py`](../../backend/adaptive/knowledge_space.py):** Define el grafo acíclico dirigido $G = (V, E)$ de 7 competencias clínicas y sus prerrequisitos. Implementado con `networkx.DiGraph`. Garantiza que la topología sea un DAG válido (sin ciclos).
* **[`knowledge_tracer.py`](../../backend/adaptive/knowledge_tracer.py):** Implementa el Bayesian Knowledge Tracing (BKT, Corbett & Anderson, 1994). Recorre el historial SQLite del estudiante en orden cronológico y aplica la regla de Bayes para actualizar $P(L_t^{(c)})$ por cada competencia $c$.
* **[`curriculum_engine.py`](../../backend/adaptive/curriculum_engine.py):** Detecta la Zona de Desarrollo Próximo (ZDP, Vygotsky 1978): $\text{ZDP} = \{c \in V \mid 0.40 \le P(L^{(c)}) \le 0.75 \land \text{prereqs dominados}\}$. Selecciona el caso del catálogo que maximiza la cobertura de nodos ZDP y genera una justificación pedagógica en lenguaje natural.

### 7.2 Endpoints REST del Subsistema Adaptativo (`routers/adaptive.py`)

| Endpoint | Método | Descripción |
| :--- | :---: | :--- |
| `/api/adaptive/next-case` | GET | Caso óptimo recomendado con justificación ZDP y nivel de dominio actual. |
| `/api/adaptive/knowledge-state` | GET | Vector completo de dominio $P(L^{(c)})$ por competencia clínica del estudiante. |
| `/api/adaptive/learning-path` | GET | Trayectoria de aprendizaje: competencias dominadas, en progreso y en ZDP. |
| `/api/adaptive/topology` | GET | Topología del grafo KST (nodos, aristas, DAG verificado) para el frontend. |

### 7.3 Componentes de Interfaz (`frontend/src/modules/adaptive/components/`)

* **[`AdaptiveNextCase.tsx`](../../frontend/src/modules/adaptive/components/AdaptiveNextCase.tsx):** Tarjeta de recomendación inteligente en la vista de catálogo. Muestra la competencia objetivo ZDP, el nivel de dominio actual y la justificación pedagógica. Botón CTA navega directamente al caso.
* **[`KnowledgeSpaceGraph.tsx`](../../frontend/src/modules/adaptive/components/KnowledgeSpaceGraph.tsx):** Modal interactivo con visualización de los 7 nodos KST, badges de estado (Dominado / ZDP / Inicial) y barras de porcentaje de dominio.

---

## 8. Analítica Institucional, Salas Colaborativas y RBAC

### 8.1 Sistema de Roles y Control de Acceso (RBAC)

El sistema define tres roles mutuamente excluyentes (`backend/models/schemas.py: UserRole`):
* **Alumno:** Acceso de lectura y resolución de casos. Sin acceso a analítica de cohorte.
* **Docente:** Panel de analítica B2B con IBF, tendencias y generación de reportes de grupo.
* **Administrador:** Catálogo completo de usuarios, rotación de claves y configuración del sistema.

La autenticación se implementa mediante JWT Bearer (HS256, `python-jose`). El middleware `get_current_user` en `auth/security.py` valida la firma y el rol en cada endpoint protegido.

### 8.2 Salas de Ateneo Sincrónicas (`routers/collaboration.py`)

Las salas de discusión colaborativa permiten a múltiples estudiantes resolver el mismo caso clínico simultáneamente. El motor de consenso agrega las respuestas individuales y genera retroalimentación grupal comparativa con el fragmento normativo del MSP. Cada sala posee un código de acceso único de 6 caracteres (alfanumérico), persistencia relacional administrada por `RoomRepository` (`backend/modules/collaboration/repository.py`) sobre `AteneoRoomModel` en SQLAlchemy y fachada de compatibilidad en `models/room_session.py`.

### 8.3 Índice de Brecha Formativa Institucional (IBF) y Alertas Docentes

El motor IBF (`models/learning_analytics.py`) calcula la distancia entre el rendimiento promedio de una cohorte y el estándar normativo MSP (8.0/10) en 4 ejes clínicos:

$$\text{IBF}_e = \max\left(0, 1 - \frac{\overline{\text{Score}}_{\text{cohorte}, e}}{8.0}\right)$$

Cuando $\text{IBF} > 0.40$, el sistema genera automáticamente una alerta de intervención curricular prioritaria para el coordinador académico visible en `CoordinatorAnalytics.tsx`.

---

## 9. Auditoría Continua de Calidad RAG, Concordancia Nosológica y Prevención de Degradación ([../../backend/tests/audit_retrieval_quality.py](../../backend/tests/audit_retrieval_quality.py))

Para prevenir la degradación silenciosa del motor de recuperación ante cambios en esquemas de datos o reindexaciones vectoriales, Ateneo+ cuenta con un subsistema de auditoría automatizada continua ejecutado en la pirámide de pruebas maestras (`backend/tests/run_all_tests.py`).

### 9.1 Dimensiones de Calidad Evaluadas

1. **Concordancia Nosológica Estricta (100% Target):** Comprueba que cada consulta de caso clínico canónico ($N=10$) recupere en su posición Top-1 fragmentos pertenecientes de forma unívoca a la Guía de Práctica Clínica oficial del MSP Ecuador asociada al caso, validando tanto el identificador normativo de documento (`gpc_id`) como el título de la guía.
2. **Profundidad de Relevancia en Top-5:** Exige que en los 5 fragmentos devueltos por el recuperador híbrido existan al menos 3 candidatos legítimos pertinentes a la guía clínica evaluada, asegurando densidad informativa y robustez ante reformulaciones.
3. **Paginación Real Auténtica ($> 1$):** Verifica que los metadatos `pagina`, `pagina_pdf` y `pagina_impresa_real` correspondan a los números de página físicos del documento oficial indexados en ChromaDB v4, erradicando la anomalía de asignación artificial a la portada (página 1).
4. **Erradicación Absoluta de Fallbacks Falsos (0% Presencia):** Prohíbe terminantemente la presencia de fragmentos sintéticos o identificadores provisionales (`fallback_gpc_001`), forzando que la recuperación opere con fail-fast estricto.
5. **Monotonía de Fusión RRF:** Valida matemáticamente que los puntajes $\text{RRF\_Score}$ calculados sobre los candidatos densos y dispersos sean estrictamente decrecientes y consistentes.
6. **Anclaje Fáctico de Citas Normativas (`_anchor_cita_to_chunk`):** Garantiza que cada dictamen emitido por el evaluador clínico vincule su cita médica al fragmento auténtico de ChromaDB v4, extrayendo el extracto textual fidedigno del MSP y bloqueando cualquier alucinación del modelo generativo.

```mermaid
graph TD
    A[Consulta de Caso Clínico] --> B[Motor RAG Híbrido retriever.py]
    B --> C[Búsqueda Densa BGE-M3]
    B --> D[Búsqueda BM25 con Filtro GPC]
    C --> E[Fusión RRF k=60]
    D --> E
    E --> F[Top-K Chunks con Metadatos Enriquecidos]
    F --> G[Suite audit_retrieval_quality.py]
    G --> H{Criterios de Aceptación}
    H -->|10/10 GPC Coincidentes| I[PASS: Concordancia Nosológica]
    H -->|Páginas > 1 Reales| J[PASS: Paginación Real]
    H -->|0 Chunks Sintéticos| K[PASS: Cero Fallbacks]
    H -->|>= 3 Chunks en Top-5| L[PASS: Profundidad Relevante]
    H -->|RRF Monótono| M[PASS: Integridad de Fusión]
```

### 9.2 Resultados de Certificación Empírica (10 Casos Canónicos Oficiales)

| Caso Clínico Canónico | GPC Oficial MSP Asociada | Pág. Real Top-1 | RRF Score | Top-5 Pertinentes | Estado Auditoría |
|---|---|---|---|---|---|
| `case_preeclampsia_01` | Trastornos Hipertensivos del Embarazo | 30 | 0.03175 | 5 / 5 | PASS |
| `case_hemorragia_01` | Prevención y Manejo de Hemorragia Postparto | 14 | 0.03226 | 5 / 5 | PASS |
| `case_tb_01` | Prevención, Diagnóstico y Control de Tuberculosis | 47 | 0.02991 | 5 / 5 | PASS |
| `case_vih_01` | Atención Integral con Infección por VIH | 39 | 0.02971 | 5 / 5 | PASS |
| `case_hta_01` | Hipertensión Arterial (HTA) | 31 | 0.02944 | 5 / 5 | PASS |
| `case_erc_01` | Enfermedad Renal Crónica | 31 | 0.03151 | 5 / 5 | PASS |
| `case_ehirn_01` | Enfermedad Hemolítica del Recién Nacido | 25 | 0.03202 | 5 / 5 | PASS |
| `case_nac_01` | Neumonía Adquirida en la Comunidad (NAC) | 32 | 0.03252 | 5 / 5 | PASS |
| `case_sepsis_neonatal_01` | Ruptura Prematura de Membranas / Sepsis Neonatal | 23 | 0.03125 | 5 / 5 | PASS |
| `case_aborto_01` | Diagnóstico y Tratamiento del Aborto Espontáneo | 17 | 0.03041 | 5 / 5 | PASS |

La suite está acoplada al ejecutor de integración continua local (`backend/tests/run_all_tests.py`), certificando que cualquier modificación futura en los extractores o modelos vectoriales mantenga el 100% de concordancia normativa.

---

## 10. Iteración MLOps `v4` (NVIDIA A100-SXM4-40GB, 52 Documentos MSP Ecuador / 9,082 Fragmentos)

La iteración `v4` consolida la cobertura normativa curricular completa desde Ciclo Básico hasta Internado Rotativo / CACES sobre **9,082 fragmentos** provenientes de **52 documentos oficiales** del Ecuador (los 51 documentos vigentes del catálogo `/library` más la 1.ª edición histórica `GPC_tuberculosis_2016.pdf`).

### 10.1 Protocolo de Entrenamiento Contrastivo (`v4`)
- **Modelo base:** `BAAI/bge-m3` (`1,024` dimensiones).
- **Dataset reproducible (`v4`):** `2,465` tripletas clínicas únicas con minería semántica de *Hard Negatives* (`1,719` train / `365` val / `381` test ciego, `0%` duplicadas, verificación SHA-256 en `backend/data/datasets/checksums_v4.sha256`).
- **Configuración en GPU:** `NVIDIA A100-SXM4-40GB`, `MultipleNegativesRankingLoss` ($\tau = 0.02$), `bfloat16`, `batch_size = 32` (31 *in-batch negatives*), `max_seq_length = 512`, `gradient_checkpointing = True`, `AdamW`, `lr = 2e-5`, `warmup_ratio = 0.10`, 5 épocas completas.
- **Índice vectorial:** `ChromaDB v4` (`chromadb==0.6.3`, colección `gpc_msp_v4`, espacio coseno HNSW, `9,082` vectores, `PRAGMA integrity_check = ok`).

### 10.2 Resultados Empíricos en Test Ciego `v4` (`N = 381` consultas sobre `9,082` fragmentos)

| Arquitectura de Recuperación | Hit@1 | Hit@3 | Hit@5 | MRR@5 | NDCG@5 |
|---|---:|---:|---:|---:|---:|
| BM25 Puro (Léxico) | 51.71% | 69.82% | 75.85% | 61.65% | 65.24% |
| BAAI/bge-m3 (Base sin Fine-Tuning) | 49.61% | 72.44% | 80.84% | 61.61% | 66.42% |
| Ateneo-BGE-M3 v3 (Iteración Anterior) | 68.77% | 82.94% | 88.98% | 76.33% | 79.48% |
| **Ateneo-BGE-M3 v4 (Fine-Tuned A100)** | **65.62%** | **84.51%** | **89.50%** | **75.23%** | **78.83%** |
| **Ensamble Híbrido RRF v4 (Propuesto)** | **65.88%** | **85.30%** | **91.34%** | **75.98%** | **79.84%** |

- **Significancia estadística (Wilcoxon Signed-Rank sobre MRR@5):**
  - `Ateneo-BGE-M3 v4` vs. `BAAI/bge-m3 Base`: $W = 1824.0$, $p = 4.54 \times 10^{-13}$.
  - `Ensamble Híbrido RRF v4` vs. `BAAI/bge-m3 Base`: $W = 2825.5$, $p = 2.00 \times 10^{-12}$.
- **Auditoría de Grounding Normativo (18 casos clínicos, top-3 de `gpc_msp_v4`):**
  - `Ateneo+ RAG Híbrido (Dense FT v4 + BM25 + RRF)`: **85.2%** (`46 / 54` afirmaciones ancladas, *Alto Grounding Normativo*).
- **Artefactos LaTeX sincronizados:** [tabla_pre_post_fine_tuning_bge_m3.tex](../1_tablas_latex/tabla_pre_post_fine_tuning_bge_m3.tex), [tabla_faithfulness_paper.tex](../1_tablas_latex/tabla_faithfulness_paper.tex) y [benchmark_summary.json](../1_tablas_latex/benchmark_summary.json).



