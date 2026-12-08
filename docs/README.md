# Índice Maestro de Documentación Técnica — Ateneo+

Este repositorio de documentación contiene los dosieres metodológicos, especificaciones de arquitectura de software, planes de escalabilidad, protocolos de reproducibilidad científica y manuales de operaciones de la plataforma **Ateneo+** (Simulador Clínico y Evaluación Médica basada en Guías de Práctica Clínica con IA RAG).

---

## 1. Estructura Jerárquica del Repositorio de Documentación

```text
docs/
├── 1_tablas_latex/                          # Tablas académicas formateadas para publicación científica
├── 2_figuras_300dpi/                        # Diagramas vectoriales y figuras de alta resolución
├── 3_documentacion_metodologica/            # Dosieres técnicos, arquitectura y protocolos experimentales
│   ├── ARQUITECTURA_MODULAR_FRONTEND.md     # Feature-Driven Vertical Slices, ViewModels y Estado
│   ├── ARQUITECTURA_MODULAR_MONOLITO_BACKEND.md # FastAPI, Repositorios, Unit of Work y Schemas
│   ├── ARQUITECTURA_RAG_Y_FINE_TUNING.md    # Pipeline RAG híbrido (denso + disperso), BGE-M3 y GPC
│   ├── ARQUITECTURA_RESILIENTE_LLM_Y_CONFIGURACION.md # Circuit breakers, reintentos y fallback defensivo
│   ├── ARQUITECTURA_SIMULADOR_HOSPITALARIO_3D_Y_PIPELINE_BLENDER.md # WebGL, Blender 5.2, PBR y triaje 3D
│   ├── ARQUITECTURA_Y_MODELADO_BASE_DE_DATOS.md # Esquema relacional SQLite, índices y migraciones
│   ├── DOSIER_TECNICO_MARKDOWN_CLINICO_Y_SEGURIDAD_DEEP_LINKING.md # AST Pipeline y Deep-Linking JWT
│   ├── CURRICULO_ADAPTATIVO_KST_Y_LEARNING_ANALYTICS.md # Knowledge Space Theory y modelos bayesianos
│   ├── MANUAL_DE_PRUEBAS_Y_BENCHMARKS.md    # Suites automatizadas de backend y frontend
│   └── METODOLOGIA_Y_REPRODUCIBILIDAD_EXPERIMENTALES.md # Protocolo de investigación y validación
├── 4_pdf_compilado/                         # Documentos y artículos científicos compilados
├── 5_capturas_sistema/                      # Evidencias visuales de la interfaz de usuario
├── 6_despliegue_y_operaciones/              # Infraestructura Docker, túneles y variables de entorno
└── 7_planes_de_escalabilidad_y_hoja_de_ruta/ # Hojas de ruta de evolución técnica
    └── PLAN_PROFESIONALIZACION_AUTH_Y_TELEMETRIA_DB.md # Especificación de persistencia y telemetría
```

---

## 2. Documentos Metodológicos Principales

### 2.1 Arquitectura e Ingeniería de Software
* [ARQUITECTURA_MODULAR_FRONTEND.md](./3_documentacion_metodologica/ARQUITECTURA_MODULAR_FRONTEND.md): Detalla la partición del cliente React + Vite PWA en módulos de dominio clínico (`cases`, `evaluation`, `collaboration`, `analytics`, `anatomy`, `assessments`, `gamification`, `library`, `study_plans`, `teacher`, `admin`, `spatial`), ViewModels desacoplados mediante custom hooks, y el sistema de diseño clínico normativo (Material 3 Canvas `#f0f4f9`, sin emojis, iconos planos transparentes).
* [ARQUITECTURA_SIMULADOR_HOSPITALARIO_3D_Y_PIPELINE_BLENDER.md](./3_documentacion_metodologica/ARQUITECTURA_SIMULADOR_HOSPITALARIO_3D_Y_PIPELINE_BLENDER.md): Especifica el entorno inmersivo WebGL en `/hospital-3d`, el pipeline determinista en Blender 5.2.3 LTS, texturas PBR procedurales (vinilo, acero, curvas ECG), cinemática en primera persona y sincronización de las 6 bahías clínicas con casos normativos de las GPC del MSP.
* [ARQUITECTURA_MODULAR_MONOLITO_BACKEND.md](./3_documentacion_metodologica/ARQUITECTURA_MODULAR_MONOLITO_BACKEND.md): Especifica el monolito modular en FastAPI, la inyección de dependencias, repositorios relacionales y el patrón Unit of Work.
* [ARQUITECTURA_Y_MODELADO_BASE_DE_DATOS.md](./3_documentacion_metodologica/ARQUITECTURA_Y_MODELADO_BASE_DE_DATOS.md): Detalla el modelo relacional ACID en `ateneo_clinical.db`, tablas maestras (`users`, `tenants`, `user_sessions`, `evaluation_history`), claves foráneas e integridad referencial.
* [DOSIER_TECNICO_MARKDOWN_CLINICO_Y_SEGURIDAD_DEEP_LINKING.md](./3_documentacion_metodologica/DOSIER_TECNICO_MARKDOWN_CLINICO_Y_SEGURIDAD_DEEP_LINKING.md): Especifica el motor de compilación AST de Markdown clínico (`ClinicalMarkdownRenderer.tsx`), los modos visuales (`standard`, `dense`, `academic`), la preservación de deep-linking con mitigación de Open Redirect (CWE-601), y el ciclo de captura reactiva de errores HTTP 401 en tiempo real.

### 2.2 Inteligencia Artificial y RAG
* [ARQUITECTURA_RAG_Y_FINE_TUNING.md](./3_documentacion_metodologica/ARQUITECTURA_RAG_Y_FINE_TUNING.md): Pipeline de recuperación híbrida (`v4`), indexación vectorial con `ChromaDB v4` (`gpc_msp_v4`, 9,082 chunks / 52 documentos) y `ateneo-bge-m3-ecuador-v4`, fine-tuning en NVIDIA A100 y evaluación estadística contra Guías de Práctica Clínica del MSP Ecuador.
* [ARQUITECTURA_RESILIENTE_LLM_Y_CONFIGURACION.md](./3_documentacion_metodologica/ARQUITECTURA_RESILIENTE_LLM_Y_CONFIGURACION.md): Estrategia de resiliencia ante contingencias de cuota o caídas de API con conmutación por error (*fallback*) a modelos alternativos.

### 2.3 Analítica del Aprendizaje, Biblioteca Curricular y Educación Médica
* [CURRICULO_ADAPTATIVO_KST_Y_LEARNING_ANALYTICS.md](./3_documentacion_metodologica/CURRICULO_ADAPTATIVO_KST_Y_LEARNING_ANALYTICS.md): Formalización matemática de la Teoría de Espacios del Conocimiento (*Knowledge Space Theory - KST*) aplicada a la navegación curricular adaptativa de casos clínicos según maestría diagnóstica.
* [DOSIER_POST_TEST_Y_PLAN_ESTUDIOS_HEURISTICO.md](./3_documentacion_metodologica/DOSIER_POST_TEST_Y_PLAN_ESTUDIOS_HEURISTICO.md): Especificación técnica del sistema de Pre-Test / Post-Test con IA y motor heurístico de planes de estudio prescriptivos basados en brechas clínicas GPC y ganancia de Hake.
* [COMPENDIO_TABLAS_Y_FIGURAS_PAPER.pdf](./4_pdf_compilado/COMPENDIO_TABLAS_Y_FIGURAS_PAPER.pdf): Compendio científico compilado en PDF con las tablas empíricas `v4` y figuras de alta resolución (300 DPI).

---

## 3. Estado de Certificación Automatizada

| Batería de Pruebas | Entorno | Casos de Prueba | Resultado |
| :--- | :--- | :---: | :---: |
| **Frontend Unit & Integration** | Vitest 5 + React Testing Library | 223 / 223 (46 suites) | **100% PASS** |
| **Backend Total Suite (Pytest)** | Pytest 9 + FastAPI TestClient (`v4`) | 147 / 147 | **100% PASS** |
| **Verificación de Tipos Estricta** | TypeScript 5 (`tsc --noEmit`) | 0 errores | **100% PASS** |
| **Compilación de Producción PWA** | Vite 6 + Rollup | 0 errores | **100% PASS** |
