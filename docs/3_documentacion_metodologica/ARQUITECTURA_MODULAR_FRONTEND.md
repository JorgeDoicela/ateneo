# Arquitectura Modular del Frontend: Feature-Driven Vertical Slices — Ateneo+ v1.0.0

Este documento técnico especifica la arquitectura, partición de módulos de dominio, desacoplamiento mediante controladores custom hooks, sistema de diseño clínico y optimización de rendimiento PWA implementados en el cliente web de **Ateneo+ (v1.0.0)**.

---

## 1. Justificación y Causa Raíz de la Arquitectura

El cliente de Ateneo+ es una aplicación de página única progresiva (*Progressive Web App - PWA*) desarrollada con React 18, Vite y Tailwind CSS, concebida para entrenamiento clínico simulado y analítica del aprendizaje médico.

### 1.1 Limitaciones del Paradigma Monolítico Anterior
Con anterioridad a esta refactorización, el frontend presentaba tres acoplamientos críticos:
1. **Acoplamiento de Estado Masivo en Vistas:** Páginas como `CaseSolve.jsx` acumulaban simultáneamente 14 variables de estado reactivo (`useState`), orquestando concurrencia de audio (Web Speech API), lectura de archivos multimodales (Data Transfer API), temporizadores por fase, transiciones del stepper y polling de evaluación. Esto impedía la prueba aislada de la lógica clínica y producía re-renderizados innecesarios del lienzo split-screen.
2. **Dispersión de Llamadas HTTP Directas:** Se realizaban invocaciones a `fetch()` sin abstracción común en componentes de página, duplicando lógica de cabeceras de autorización Bearer JWT, serialización multipart/form-data y resolución de URLs para túneles remotos (Cloudflare Tunnel).
3. **Carga Monolítica de Bundle (Sin Code-Splitting):** La totalidad de los módulos administrativos (`AdminDashboard`), docentes (`TeacherDashboard`, `CoordinatorAnalytics`), de investigación (`ScientificBenchmarkView`) y salas sincrónicas (`AteneoRoom`) se agrupaban en el bundle inicial de arranque, aumentando el tiempo de carga en dispositivos móviles hospitalarios.

### 1.2 Solución Arquitectónica: Feature-Driven Slices con ViewModel Hooks
Se adoptó una arquitectura basada en **Vertical Slices orientados a Dominio Clínico** complementados por una capa transversal compartida (**Core Shared**), donde:
* Cada subdominio clínico es autónomo y encapsula sus propios contratos de API tipados, controladores de estado en forma de custom hooks y componentes de presentación en TypeScript estricto (`.ts` / `.tsx`).
* Los componentes de interfaz gráfica (UI) son puramente declarativos y reciben datos y despachadores desde los custom hooks que actúan como ViewModels.
* Se integra **TanStack Query v5** para el manejo declarativo del estado del servidor (caché, revalidaciones defensivas y sincronización asíncrona), **Zustand v5** para almacenamiento de estado atómico en cliente y sesiones en curso, y **Zod v4** para validación de contratos en los bordes de la red.
* Se erradicaron las capas fachadas legadas (`src/pages/`, `src/components/`, `src/api/`), consolidando un árbol limpio donde la suite de pruebas unitarias y de integración consume directamente los módulos de dominio.

---

## 2. Principios de Diseño y Jerarquía Visual Médica

La interfaz de usuario implementa el sistema de diseño clínico normativo de Ateneo+ regido por los siguientes criterios inmutables:

* **Paleta de Precisión Institucional:** Lienzo base Material 3 en color gris médico `#f0f4f9` (`bg-slate-50`), tarjetas clínicas elevadas en blanco puro `#ffffff` con radio de curvatura amplio (`rounded-[28px]`), y gradiente institucional tricolor Cyan Clínico (`#06b6d4`), Azul Royal (`#2563eb`) y Violeta IA (`#7c3aed`).
* **Iconografía Plana y Transparente:** Prohibición absoluta de envolver iconos de la librería `lucide-react` en cajas con fondos artificiales (`bg-blue-50`, `bg-slate-100`) o bordes perimetrales circulares. Los iconos se renderizan directamente con su color semántico (`text-cyan-600`, `text-blue-600`, etc.).
* **Campos Flotantes Outlined (Google Accounts Pattern):** Entradas de texto implementadas mediante `FloatingLabelInput`, donde la etiqueta descansa centrada y se anima hacia el borde superior reduciendo su escala tipográfica al recibir foco o contener texto.
* **Prohibición Total de Emojis:** Ningún elemento visual, badge, modal, mensaje de error o dictamen de retroalimentación contiene caracteres decorativos Unicode (emojis).

---

## 3. Diagrama de Arquitectura del Frontend

```mermaid
graph TD
    subgraph Routing_Layer [Capa de Enrutamiento y Code-Splitting]
        Router["AppRoutes (React.lazy + Suspense)"]
        Guard["ProtectedRoute (RBAC: Alumno, Docente, Admin)"]
    end

    subgraph Feature_Modules [Módulos de Dominio Clínico (modules/)]
        subgraph Mod_Cases [Casos Clínicos (cases/)]
            CasePage["CaseList"]
            CaseHook["useCases"]
            CaseApi["casesApi"]
            CaseCard["CaseCard"]
            CaseTabs["CaseFilterTabs"]
        end

        subgraph Mod_Eval [Evaluación y Simulación (evaluation/)]
            EvalPage["CaseSolve"]
            SolverHook["useCaseSolver"]
            VoiceHook["useVoiceRecognition"]
            EvalApi["evaluationApi"]
            Stepper["SimulationStepper"]
            UploadZone["ImageUploadZone"]
            VoiceBtn["VoiceInputButton"]
            FeedCard["FeedbackCard / PhaseFeedbackCard"]
        end

        subgraph Mod_Collab [Colaboración Sincrónica (collaboration/)]
            RoomPage["AteneoRoom"]
            RoomHook["useAteneoRoom"]
            CollabApi["collaborationApi"]
        end

        subgraph Mod_Adaptive [Currículo Adaptativo (adaptive/)]
            AdaptiveHook["useAdaptiveCurriculum"]
            AdaptiveApi["adaptiveApi"]
            NextCard["AdaptiveNextCase"]
            GraphKST["KnowledgeSpaceGraph"]
        end

        subgraph Mod_Analytics [Analítica Docente e Investigación (analytics/)]
            TeacherPage["TeacherDashboard"]
            AdminPage["AdminDashboard"]
            BenchmarkPage["ScientificBenchmarkView"]
            AnalyticsHook["useAnalytics"]
            AnalyticsApi["analyticsApi"]
            Radar["SkillRadarChart"]
            Trends["ReasoningTrends"]
            Coord["CoordinatorAnalytics"]
        end

        subgraph Mod_Auth [Autenticación (auth/)]
            LoginPage["Login"]
            RegisterPage["Register"]
            AuthApi["authApi"]
        end

        subgraph Mod_Spatial [Simulador Hospitalario 3D (spatial/)]
            SpatialPage["Hospital3DPage"]
            SpatialStore["useSpatialStore"]
            WardScene["HospitalWardScene (GLB PBR)"]
            CharCtrl["CharacterController"]
            BedBadge["BedInteractionBadge (Html 3D)"]
            BedTablet["ClinicalBedsideTablet"]
        end
    end

    subgraph Core_Shared [Capa Transversal Compartida (core/)]
        HTTP["httpClient (Fetch Wrapper + Bearer JWT)"]
        UI_Components["FloatingLabelInput | ClinicalButton | ClinicalCard | ClinicalBadge"]
        Layouts["AppLayout | Navbar"]
    end

    Router --> Guard
    Guard --> CasePage
    Guard --> EvalPage
    Guard --> RoomPage
    Guard --> TeacherPage
    Guard --> AdminPage
    Guard --> BenchmarkPage
    Guard --> SpatialPage
    Router --> LoginPage
    Router --> RegisterPage

    CasePage --> CaseHook
    CaseHook --> CaseApi
    CaseApi --> HTTP

    EvalPage --> SolverHook
    SolverHook --> VoiceHook
    SolverHook --> EvalApi
    EvalApi --> HTTP

    RoomPage --> RoomHook
    RoomHook --> CollabApi
    CollabApi --> HTTP

    TeacherPage --> AnalyticsHook
    AnalyticsHook --> AnalyticsApi
    AnalyticsApi --> HTTP
```

---

## 4. Estructura de Directorios del Código Fuente

```text
frontend/src/
├── types/                                  # Contratos e interfaces de TypeScript estrictos (index.ts)
├── core/                                   # Capa transversal compartida (agnóstica de dominio)
│   ├── http/
│   │   ├── httpClient.ts                   # Cliente HTTP base con Bearer JWT, serialización y control de errores
│   │   └── eventStreamClient.ts            # Cliente SSE para streaming continuo de debriefing socrático
│   ├── realtime/
│   │   └── socketClient.ts                 # Cliente WebSocket tipado con reconexión exponencial y heartbeat
│   ├── storage/
│   │   ├── offlineDb.ts                    # Persistencia IndexedDB nativa tipada (cases, outbox, evaluations)
│   │   └── useConnectivitySync.ts          # Hook orquestador de sincronización de fondo (Outbox Pattern)
│   ├── query/
│   │   └── queryClient.ts                  # Cliente TanStack Query centralizado con políticas de resiliencia
│   ├── ui/
│   │   ├── FloatingLabelInput.tsx          # Input con etiqueta flotante animada
│   │   ├── ClinicalButton.tsx              # Botón institucional con variantes primario/outline
│   │   ├── ClinicalCard.tsx                # Tarjeta blanca redondeada (rounded-[28px])
│   │   └── ClinicalBadge.tsx               # Indicadores de estado planos sin cajas decorativas
│   └── layouts/
│       ├── Navbar.tsx                      # Barra de navegación institucional y perfil
│       └── AppLayout.tsx                   # Layout maestro con contenedor de lienzo #f0f4f9
│
├── modules/                                # Módulos de dominio verticalmente particionados
│   ├── auth/                               # Autenticación, Zustand store y control de acceso RBAC
│   │   ├── api/authApi.ts
│   │   ├── store/useAuthStore.ts
│   │   ├── schemas.ts                      # Validación Zod en tiempo de ejecución
│   │   ├── components/ProtectedRoute.tsx
│   │   ├── pages/Login.tsx
│   │   └── pages/Register.tsx
│   ├── cases/                              # Catálogo y filtrado de casos clínicos normativos
│   │   ├── api/casesApi.ts
│   │   ├── hooks/useCases.ts
│   │   ├── schemas.ts                      # Validación Zod de casos y fases
│   │   ├── components/CaseCard.tsx
│   │   ├── components/CaseFilterTabs.tsx
│   │   └── pages/CaseList.tsx
│   ├── evaluation/                         # Simulación clínica, voz, paraclínicos, store y RAG
│   │   ├── api/evaluationApi.ts
│   │   ├── store/useClinicalCaseSessionStore.ts
│   │   ├── hooks/useCaseSolver.ts
│   │   ├── hooks/useVoiceRecognition.ts
│   │   ├── schemas.ts                      # Validación Zod de evaluaciones
│   │   ├── components/SimulationStepper.tsx
│   │   ├── components/ImageUploadZone.tsx
│   │   ├── components/VoiceInputButton.tsx
│   │   ├── components/EvaluationGameLoader.tsx
│   │   ├── components/PdfViewerModal.tsx
│   │   ├── components/PhaseFeedbackCard.tsx
│   │   ├── components/FeedbackCard.tsx
│   │   └── pages/CaseSolve.tsx
│   ├── collaboration/                      # Salas colaborativas y votación de consenso
│   │   ├── api/collaborationApi.ts
│   │   ├── store/useAteneoRoomStore.ts
│   │   ├── hooks/useAteneoRoom.ts
│   │   └── pages/AteneoRoom.tsx
│   ├── adaptive/                           # Algorítmica adaptativa KST, BKT y ZDP
│   │   ├── api/adaptiveApi.ts
│   │   ├── hooks/useAdaptiveCurriculum.ts
│   │   ├── components/AdaptiveNextCase.tsx
│   │   └── components/KnowledgeSpaceGraph.tsx
│   └── analytics/                          # Analítica B2B, dashboard docente y benchmarks
│       ├── api/analyticsApi.ts
│       ├── hooks/useAnalytics.ts
│       ├── components/SkillRadarChart.tsx
│       ├── components/ReasoningTrends.tsx
│       ├── components/CoordinatorAnalytics.tsx
│       ├── components/ScientificBenchmarkView.tsx
│       ├── pages/AdminDashboard.tsx
│       └── pages/TeacherDashboard.tsx
│
├── routes/
│   └── AppRoutes.tsx                       # Rutas con lazy loading (React.lazy + Suspense)
├── context/
│   └── AuthContext.tsx                     # Fachada contextual para compatibilidad con suites de pruebas
├── App.tsx                                 # Entrada con QueryClientProvider, BrowserRouter y AuthProvider
└── main.tsx                                # Montaje del árbol DOM con React 18
```

---

## 5. Catálogo Exhaustivo de Módulos de Dominio

### 5.1 Módulo `auth` (Seguridad y Control de Acceso RBAC)
* **Responsabilidad:** Inicio de sesión en dos pasos estilo Google Workspace, almacenamiento seguro del token JWT en `localStorage`, y protección de rutas según el rol del usuario (`student`, `teacher`, `admin`).
* **Componentes Principales:**
  - `Login.tsx`: Formulario con validación de correo institucional y contraseña mediante `FloatingLabelInput`, enlace a registro y alerta por bloqueo temporal.
  - `Register.tsx`: Formulario de auto-registro institucional con detección en tiempo real de universidad u hospital según el dominio (`@uce.edu.ec`, `@usfq.edu.ec`, `@ateneo.edu.ec`), validación de robustez de contraseña y enlace bidireccional a login.
  - `ProtectedRoute.tsx`: Componente guardián que verifica autenticación y nivel de rol autorizado antes de renderizar la vista hija.
* **Cliente API:** `authApi.login(email, password)`, `authApi.register(data)`, `authApi.getMe()`, `authApi.getUsers()`.

### 5.2 Módulo `cases` (Catálogo Clínico)
* **Responsabilidad:** Carga, búsqueda semántica y filtrado por especialidad médica de los 10 casos clínicos canónicos GPC del MSP.
* **Hook ViewModel (`useCases`):**
  - Desacopla el estado de búsqueda (`searchQuery`), filtro por categoría (`activeCategory`), estado de carga y recarga asíncrona.
  - Provee la lista computada de categorías únicas deducidas de los casos disponibles.
* **Componentes de Presentación:**
  - `CaseCard.tsx`: Tarjeta con badges de dificultad, especialidad, tiempo estimado y botón de inicio.
  - `CaseFilterTabs.tsx`: Píldoras de filtrado horizontal por especialidad clínica.
* **Cliente API:** `casesApi.getCases()`, `casesApi.getCaseById(id)`.

### 5.3 Módulo `evaluation` (Simulador Clínico Split-Screen y Fusión Multimodal)
* **Responsabilidad:** Orquestar el flujo de resolución de casos clínicos en dos modalidades: directa (evaluación completa en un solo paso) y progresiva por fases clínicas (Fase 1: Anamnesis, Fase 2: Exámenes e Interpretación de Estudios, Fase 3: Tratamiento y Conducta MSP).
* **Hook ViewModel (`useCaseSolver`):**
  - Gestiona el razonamiento clínico del estudiante (`reasoning`), archivos paraclínicos adjuntos (`attachedFiles`), etapa actual de la simulación (`currentPhase`), estados de carga (`isEvaluating`, `isLoadingPdf`) y visualización de resultados (`evaluationResult`, `phaseFeedbacks`).
  - Implementa la lógica para invocar `evaluationApi.evaluateDirect()` o `evaluationApi.evaluatePhase()`, calculando el avance porcentual del caso.
  - Gestiona la visualización previa e interactiva de estudios radiográficos y de laboratorio.
* **Hook de Entrada de Voz (`useVoiceRecognition`):**
  - Encapsula el ciclo de vida del reconocimiento de voz nativo (`webkitSpeechRecognition` / `SpeechRecognition`), configurando el dialecto local ecuatoriano (`es-EC`) con reinicio defensivo ante pausas de dictado y manejo de errores.
* **Componentes de Interfaz:**
  - `SimulationStepper.tsx`: Barra de progreso de fases con estado completado/activo y tiempo transcurrido.
  - `ImageUploadZone.tsx`: Zona de arrastre y selección de estudios diagnósticos con etiquetado automático (Rx, ECG, Labs) y eliminación individual accesible.
  - `VoiceInputButton.tsx`: Botón de control de dictado por voz con indicador de grabación activo.
  - `EvaluationGameLoader.tsx`: Pantalla de carga clínica animada con recomendaciones formativas mientras se ejecuta la inferencia multimodal en el backend.
  - `PhaseFeedbackCard.tsx`: Dictamen estructurado por fase clínica con desglose de hallazgos y botón de transición a la siguiente fase.
  - `FeedbackCard.tsx`: Dictamen final con puntaje global, desglose por competencias, justificación basada en GPC del MSP y verificación criptográfica de fidelidad normativa (*Faithfulness Score*).
  - `ClinicalStudyViewer.tsx`: Visor diagnóstico interactivo acelerado en Canvas HTML5 para paraclínicos (ECG y Rx) a 60 FPS con ventana radiológica y calibrador milimétrico.
  - `SocraticDebriefModal.tsx`: Modal conversacional de tutoría socrática multiturno con streaming en tiempo real (SSE).

### 5.4 Módulo `collaboration` (Ateneo Room Sincrónico y Consenso Hospitalario)
* **Responsabilidad:** Salas de discusión clínica sincrónica y debate diagnóstico moderadas por docentes, donde cohortes de estudiantes analizan un caso clínico en tiempo real bajo dos dinámicas formativas configurables:
  - **Modalidad de Resolución Individual:** Cada estudiante redacta y somete de forma autónoma su dictamen diagnóstico estructurado. El docente audita en vivo las entregas, consulta los puntajes emitidos por el evaluador RAG y visualiza la distribución de brechas formativas de la cohorte.
  - **Modalidad de Ateneo en Grupo (Co-escritura en Vivo):** Los estudiantes redactan colectivamente en un lienzo sincrónico compartido impulsado por WebSockets. Las adiciones se difunden con debounce de 150 ms, mostrando indicadores de presencia activa de quién está redactando (`activeTypers`), y emitiendo un único dictamen consensuado de junta médica evaluado contra las GPC de Ecuador.
* **Ciclo Secuencial de Moderación en 4 Fases Clínicas:**
  1. *Fase 1 (Espera y Quórum):* Antesala de conexión con visualización prominente del código institucional (`ATENEO-XXXX`) optimizado para proyección en aula o teleconferencia, contador de participantes en línea y aviso formal de investigación formativa y prueba piloto.
  2. *Fase 2 (Resolución Diagnóstica):* Desbloqueo del formulario individual o del lienzo de co-escritura grupal con sincronización reactiva en tiempo real.
  3. *Fase 3 (Discusión y Debriefing Socrático):* Sellado del lienzo en modo solo lectura, apertura del debriefing clínico colectivo y activación opcional de canal de audio WebRTC bidireccional (`VoiceRoomBar`).
  4. *Fase 4 (Ateneo Finalizado y Resultados Consolidados):* Publicación inmediata de la tabla consolidada de resultados para docentes y estudiantes, ranking de calificaciones sobre 10, porcentaje de quórum y auditoría transparente de dictámenes clínicos entre pares para el aprendizaje socrático.
* **Hook ViewModel (`useAteneoRoom`):**
  - Orquesta la conexión full-duplex con `AteneoSocketClient`, persistencia local de estado en `useAteneoRoomStore` y reconciliación reactiva ante reconexiones.
  - Administra el estado de red (`CONNECTED`, `CONNECTING`, `RECONNECTING`, `DISCONNECTED`), contador en vivo y degradación a sondeo de respaldo (2.5s).
  - Gestiona la co-escritura (`collaborativeText`, `handleCollaborativeTextChange`), indicadores de mecanografía y envío de veredicto colectivo (`submitGroupVerdict`).
  - Provee la transición de fases gobernada por el moderador (`updateRoomStatus`) y normalización automática de códigos de acceso.

### 5.5 Módulo `adaptive` (Motor de Currículo Adaptativo)
* **Responsabilidad:** Integrar la teoría de espacios de conocimiento (*Knowledge Space Theory - KST*) y el rastreo de conocimiento bayesiano (*Bayesian Knowledge Tracing - BKT*) para guiar al estudiante hacia la Zona de Desarrollo Próximo (ZDP).
* **Hook ViewModel (`useAdaptiveCurriculum`):**
  - Recupera la trayectoria de aprendizaje del estudiante, probabilidad de dominio por competencia $P(L)$ y recomendación pedagógica del siguiente caso a resolver.
* **Componentes Visuales:**
  - `AdaptiveNextCase.tsx`: Tarjeta de recomendación con la justificación psicométrica explícita generada por el motor adaptativo.
  - `KnowledgeSpaceGraph.tsx`: Renderizado de la red dirigida topológica de las 7 competencias médicas en SVG nativo, con coloreado según nivel de maestría alcanzado y modal interactivo de detalle.

### 5.6 Módulo `analytics` (Analítica de Aprendizaje y Benchmarking Científico)
* **Responsabilidad:** Monitorización longitudinal del razonamiento clínico individual y por cohortes institucionales, visualización de brechas formativas mediante el Índice de Brecha Formativa (IBF) y consulta de métricas experimentales del paper.
* **Hook ViewModel (`useAnalytics`):**
  - Centraliza la obtención de estadísticas históricas de evaluaciones, métricas del radar de competencias y distribución del IBF institucional.
* **Componentes Analíticos:**
  - `SkillRadarChart.tsx`: Gráfico de radar SVG estandarizado en los 4 ejes de razonamiento clínico (Diagnóstico, Terapéutica, Paraclínicos, Normativa MSP).
  - `ReasoningTrends.tsx`: Gráfica longitudinal de evolución de calificaciones y latencia de razonamiento.
  - `CoordinatorAnalytics.tsx`: Panel docente B2B con identificación de brechas formativas críticas ($\text{IBF} > 0.40$), moderadas y leves, con alertas automáticas para refuerzo pedagógico.
  - `ScientificBenchmarkView.tsx`: Consola de visualización de métricas científicas publicables (Hit@k, MRR, NDCG, Ganancia de Hake $g=0.74$, $p<0.0001$).

---

## 6. Patrón ViewModel / Custom Hook Controller

La separación entre presentación visual y lógica de negocio se logra mediante el patrón de **Custom Hooks como ViewModels**:

```javascript
// Contrato de separación en CasoSolve.jsx
export default function CaseSolve() {
  const { id } = useParams();
  
  // El hook encapsula la totalidad del estado reactivo, efectos y llamadas de red
  const {
    clinicalCase,
    loading,
    error,
    reasoning,
    setReasoning,
    attachedFiles,
    handleFilesSelected,
    handleRemoveFile,
    isEvaluating,
    evaluationResult,
    handleEvaluateDirect,
    handleEvaluatePhase,
    currentPhase,
    isPhaseSimulation,
    // ...
  } = useCaseSolver(id);

  if (loading) return <EvaluationGameLoader />;
  if (error) return <ErrorMessage message={error} />;

  // La vista es puramente declarativa y mapea estado a componentes UI
  return (
    <AppLayout>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
        <CaseNarrativePanel clinicalCase={clinicalCase} />
        <CaseResolutionPanel
          reasoning={reasoning}
          onReasoningChange={setReasoning}
          files={attachedFiles}
          onFilesSelected={handleFilesSelected}
          onRemoveFile={handleRemoveFile}
          onEvaluate={handleEvaluateDirect}
        />
      </div>
    </AppLayout>
  );
}
```

> [!NOTE]
> Este desacoplamiento permite que los componentes de presentación se prueben unitariamente con mocks simples de funciones y propiedades, mientras que los hooks se auditan con `@testing-library/react-hooks` sin necesidad de montar jerarquías complejas de DOM.

---

## 7. Enrutamiento, Code-Splitting Dinámico y Rendimiento PWA

### 7.1 Carga Perezosa con `React.lazy` y `Suspense`
Todas las páginas principales se cargan bajo demanda mediante importaciones dinámicas en `AppRoutes.jsx`:

```javascript
const CaseList = lazy(() => import('../modules/cases/pages/CaseList'));
const CaseSolve = lazy(() => import('../modules/evaluation/pages/CaseSolve'));
const AteneoRoom = lazy(() => import('../modules/collaboration/pages/AteneoRoom'));
const TeacherDashboard = lazy(() => import('../modules/analytics/pages/TeacherDashboard'));
const AdminDashboard = lazy(() => import('../modules/analytics/pages/AdminDashboard'));
const ScientificBenchmarkView = lazy(() => import('../modules/analytics/components/ScientificBenchmarkView'));
const Login = lazy(() => import('../modules/auth/pages/Login'));
```

### 7.2 Métricas de Compilación en Producción (`vite build`)
La división en trozos (*code-splitting*) produjo una reducción drástica del paquete de entrada inicial:

| Artefacto Generado | Tamaño (Sin Comprimir) | Tamaño Comprimido (gzip) | Rol del Chunk |
| :--- | :---: | :---: | :--- |
| `dist/assets/index.js` | **184.88 kB** | **60.33 kB** | Núcleo base (React, Router, Core UI, Contexto) |
| `dist/assets/index.css` | **45.11 kB** | **8.67 kB** | Sistema de diseño Tailwind CSS y animaciones |
| `dist/assets/CaseSolve.js` | **44.02 kB** | **12.24 kB** | Simulador clínico multimodal (cargado al abrir caso) |
| `dist/assets/CaseList.js` | **33.91 kB** | **9.37 kB** | Catálogo clínico y recomendador ZDP |
| `dist/assets/TeacherDashboard.js` | **15.08 kB** | **4.48 kB** | Analítica docente e IBF de cohorte |
| `dist/assets/AteneoRoom.js` | **9.13 kB** | **3.16 kB** | Sala de consenso socrático en vivo |
| `dist/assets/ScientificBenchmarkView.js`| **7.76 kB** | **2.65 kB** | Consola de investigación y ablación |
| `dist/assets/AdminDashboard.js` | **6.64 kB** | **2.14 kB** | Consola de administración de usuarios |
| `dist/assets/Login.js` | **4.79 kB** | **2.00 kB** | Formulario de autenticación flotante |
| `dist/sw.js` | PWA Workbox | Precache activo (26 entradas) | Service Worker para funcionamiento offline/móvil |

> [!TIP]
> El chunk inicial disminuyó de 338 kB a 184 kB (~45% de reducción), acelerando el tiempo hasta la interacción (*Time to Interactive - TTI*) en dispositivos de baja potencia en hospitales públicos.

---

## 8. Módulos Avanzados de Interacción, Tiempo Real y Resiliencia

La arquitectura implementada incorpora formalmente cinco subsistemas de alta tecnología para el entrenamiento clínico moderno:

### 8.1 Debriefing Socrático Multiturno con Streaming SSE (Server-Sent Events)
* **Implementación:** `src/core/http/eventStreamClient.ts`, `useSocraticDebriefStore.ts`, `StreamingMarkdownViewer.tsx` y `SocraticDebriefModal.tsx`.
* **Mecanismo:** Consume el endpoint `POST /api/evaluate/socratic-turn` mediante streams HTTP continuos (`ReadableStream`), renderizando el diálogo pedagógico token por token en tiempo real.
* **Control de Concurrencia:** Incorpora `AbortController` para cancelación limpia de inferencias, discriminación de roles (`estudiante` / `tutor`) y citas normativas del MSP vinculadas directamente a las omisiones clínicas.
* **Resiliencia:** Conectado con el Circuit Breaker del Gateway LLM en backend para evitar bloqueos por cuota o latencia.

### 8.2 Salas Colaborativas de Consenso en Tiempo Real con WebSockets
* **Implementación:** `src/core/realtime/socketClient.ts`, `useAteneoRoom.ts`, `useAteneoRoomStore.ts` y vista interactiva en `AteneoRoom.tsx`.
* **Mecanismo:** Conexión persistente full-duplex vía WebSocket (`ws://` / `wss://`) hacia `@router.websocket("/ws/{room_code}")` con proxy reverso en Vite (`ws: true`) hacia el backend FastAPI.
* **Protocolo de Mensajería y Co-escritura en Vivo:**
  - `IDENTIFY`: Registro reactivo de identidad clínica del estudiante/docente al conectar.
  - `COLLAB_TEXT_UPDATE` $\rightarrow$ `COLLAB_TEXT_SYNC`: Difusión en tiempo real del borrador colectivo de ateneo con *debounce* de 150 ms para mitigar colisiones y sobrecarga de red.
  - `COLLAB_TYPING` $\rightarrow$ `COLLAB_TYPING_INDICATOR`: Presencia y telemetría de redactores activos en el lienzo compartido.
  - `PHASE_TRANSITION` y `ROOM_STATE_UPDATED`: Orquestación atómica de las 4 fases de moderación clínica del ateneo.
  - `GROUP_ANSWER_SUBMITTED`: Notificación masiva con el veredicto colegiado evaluado por el motor RAG contra las GPC de Ecuador.
* **Ciclo de Vida Defensivo en React 18 (StrictMode Safe):**
  - Desacoplamiento previo de listeners en `disconnect()` antes de invocar `ws.close()`, eliminando el warning de Chromium si el socket se cierra en estado transitorio `CONNECTING` (0).
* **Resiliencia y Reconciliación Híbrida:**
  - Latidos periódicos cada 20 segundos y reconexión exponencial con *jitter*.
  - *Fallback* de sondeo rápido cada 2.5 segundos ante desconexión o desincronización transitoria, y revalidación reactiva ante eventos de foco de ventana (`focus` y `visibilitychange`).
* **Resultados Consolidados de la Cohorte:**
  - Al transicionar a la fase `finalizado`, se despliega una tarjeta de auditoría completa con el ranking de calificaciones, desglose de aciertos, omisiones normativas y acceso a los dictámenes entre pares para debriefing pedagógico.

### 8.3 Visor Diagnóstico de Paraclínicos en Canvas Acelerado por GPU
* **Implementación:** `src/modules/evaluation/components/ClinicalStudyViewer.tsx`.
* **Mecanismo:** Lienzo nativo sobre HTML5 Canvas acelerado por hardware con bucle `requestAnimationFrame` renderizando a 60 FPS estables.
* **Herramientas Clínicas:**
  - Paneo libre y zoom continuo entre 60% y 800%.
  - Ventana radiológica diagnóstica: brillo (40% - 180%), contraste (50% - 220%) e inversión negativo/positivo para estudios de tórax y óseos.
  - Calibrador electrocardiográfico: rejilla milimétrica estándar calibrada (25 mm/s en tiempo, 10 mm/mV en amplitud).
  - Modo pantalla completa para análisis detallado en salas de guardia o estaciones médicas.

### 8.4 Resiliencia Hospitalaria y Modo Offline-First (IndexedDB + Outbox Pattern)
* **Implementación:** `src/core/storage/offlineDb.ts`, `src/core/storage/useConnectivitySync.ts` y píldora de estado en `Navbar.tsx`.
* **Mecanismo:** Base de datos IndexedDB tipada (`ateneo_offline_v1`) con almacenes locales para casos clínicos (`cases`), cola de salida (*Outbox buffer*) y resultados cacheados (`evaluations`).
* **Sincronización en Segundo Plano:** El hook `useConnectivitySync` supervisa eventos de red (`online`/`offline`). Cuando el usuario resuelve un caso sin conexión, la respuesta se firma y encola localmente; al restablecerse la conectividad, el orquestador despacha automáticamente las evaluaciones acumuladas al clúster central.
* **Degradación Transparente:** En entornos headless o navegadores sin IndexedDB, el sistema conmuta automáticamente a almacenamiento en memoria volátil sin arrojar excepciones.

### 8.5 Automatización de Pruebas End-to-End (E2E) con Playwright y Core Web Vitals
* **Implementación:** `playwright.config.ts` y especificaciones completas en `frontend/e2e/`:
  - `auth-and-rbac.spec.ts`: Flujo de autenticación con floating labels y protección RBAC.
  - `clinical-catalog.spec.ts`: Navegación de casos, búsqueda reactiva y responsividad móvil.
  - `clinical-study-viewer.spec.ts`: Resolución split-screen 50/50 y visor Canvas de paraclínicos.
  - `core-web-vitals.spec.ts`: Auditoría de rendimiento clínico en cliente (LCP < 2.5s, CLS < 0.1, TTFB < 1.0s, DOM Interactive < 3.5s).
* **Multi-Navegador:** Ejecución nativa sobre Google Chrome, Microsoft Edge y emulación móvil de smartphone (Pixel 5).

### 8.6 Visor Diagnóstico de Imagenología Médica Estándar (DICOM / PACS / WADO-RS)
* **Implementación:** `src/types/dicom.ts`, `src/modules/evaluation/components/DicomStudyViewer.tsx` y carga perezosa (`React.lazy`) en `CaseSolve.tsx`.
* **Mecanismo:** Negatoscopio digital Canvas 2D con reconstrucción multiplanar ortogonal (MPR: cortes Axial, Coronal y Sagital) optimizado para series de Tomografía Computarizada (TC) y Resonancia Magnética (RM).
* **Presets de Ventana Hounsfield (HU):**
  - Ventana Pulmonar: Nivel -600 HU, Ancho 1500 HU (evaluación de parénquima y consolidaciones).
  - Ventana Ósea: Nivel +300 HU, Ancho 1800 HU (líneas de fractura y cortical).
  - Ventana Mediastínica/Tejidos Blandos: Nivel +40 HU, Ancho 400 HU.
  - Ventana Cerebral: Nivel +40 HU, Ancho 80 HU.
* **Herramientas Métricas:** Caliper métrico euclidiano interactivo con conversión a escala física milimétrica real (`pixelSpacing`), visualización de valor HU puntual bajo el cursor e inversión de polaridad fotométrica (`MONOCHROME1` / `MONOCHROME2`).
* **Optimización de Rendimiento:** Aislado en su propio chunk de código (`dist/assets/DicomStudyViewer.js`, 17.43 kB / 6.10 kB gzip) sin recargar la vista principal del caso.

### 8.7 Motor de Evaluación Clínica Estructurada (OSCE / ECOE) Anti-Trampa
* **Implementación:** `src/types/osce.ts`, `src/modules/cases/hooks/useOsceCircuit.ts` y `src/modules/cases/components/OsceStationView.tsx`.
* **Sincronización Horaria y Deriva Temporal:** Cálculo de deriva entre reloj de cliente y servidor (`skewMs = serverNow - clientNow`) mediante ticker de compensación continua, previniendo la alteración o congelamiento del tiempo de examen por manipulación del reloj del sistema operativo.
* **Flujo Multiestación Cronometrado:**
  - Período de lectura previa (`READING_INSTRUCTIONS`) con transición automática.
  - Estación activa (`STATION_ACTIVE`) con temporizador clasificado por código de urgencia médica (Azul $\rightarrow$ Ámbar $\rightarrow$ Rojo crítico pulsante en los últimos 60 segundos).
  - Bloqueo forzado instantáneo de edición ante evento de expiración (`expiradoPorServidor: true`).
* **Firma Criptográfica SHA-256:** Generación de acta de respuesta con hash SHA-256 nativo (`SubtleCrypto`) sellando la entrega con el timestamp del servidor para auditorías de acreditación médica.

### 8.8 Tele-Simulación y Audio Streaming Bidireccional (WebRTC)
* **Implementación:** `src/core/realtime/webrtcClient.ts`, `src/modules/collaboration/components/VoiceRoomBar.tsx` y `AteneoRoom.tsx`.
* **Arquitectura de Audio Clínico:**
  - `RTCPeerConnection` con STUN y señalización desacoplada sobre el canal WebSocket existente de la sala (`WEBRTC_SIGNAL`).
  - Captura con procesamiento de señal: cancelación de eco acústico (`echoCancellation: true`), supresión de ruido de fondo hospitalario (`noiseSuppression: true`), control automático de ganancia (`autoGainControl: true`) y muestreo Opus a 48 kHz.
  - Medidor de voz (VU meter) con Web Audio API (`AudioContext`, `AnalyserNode`) con normalización de volumen medio y detección de habla activa (`isSpeaking`).
  - Roles de moderación docente con silenciado remoto y desconexión determinística de pistas de medios (`MediaStreamTrack.stop()`).

### 8.9 Arquitectura Multi-Tenancy UI y ThemeProvider Institucional
* **Implementación:** `src/core/theme/tokens.ts`, `src/core/theme/ThemeProvider.tsx` y selector en `Navbar.tsx`.
* **Inyección Dinámica de Tokens CSS:** Inyección en tiempo de ejecución de variables CSS nativas (`--ateneo-brand-primary`, `--ateneo-surface-canvas`, `--ateneo-card-radius`, `--ateneo-brand-gradient`) en `document.documentElement` y atributo `data-tenant`.
* **Cálculo Algorítmico de Accesibilidad WCAG AA:** Implementación algorítmica de luminancia relativa y ratio de contraste según ISO-9241-3 (`calculateContrastRatio`), asegurando que la totalidad de los temas institucionales superen la norma WCAG AA ($\ge 4.5:1$ sobre fondo blanco).
* **Catálogo de Sedes Médicas:**
  - `default`: Sistema Nacional Ateneo+ (`#2563eb`, ratio 5.17:1, GPC MSP Ecuador).
  - `uce`: Universidad Central del Ecuador (`#0f4c81`, ratio 8.21:1, Cátedra UCE/MSP).
  - `usfq`: Universidad San Francisco de Quito (`#991b1b`, ratio 7.00:1, COCSA USFQ).
  - `msp_hospital`: Hospital Docente RPIS (`#047857`, ratio 5.15:1, Protocolos de Emergencia MSP).
* **Resolución en Cascada:** (1) clave de persistencia `ateneo_active_tenant` en `localStorage`, (2) subdominio de acceso (`uce.ateneo.edu.ec`), y (3) fallback resiliente a `default`.

### 8.10 Internacionalización Tipada y Localización Nosológica (i18n)
* **Implementación:** `src/core/i18n/i18n.ts`, `useI18n.ts`, `nosologyAdapter.ts`, `src/types/i18n.ts` y diccionarios modulares en `src/core/i18n/locales/`.
* **Tipado Estricto de Traducciones:** Contrato `AteneoTranslationResources` que obliga en tiempo de compilación con TypeScript a que las variantes regionales completen el 100% de las claves en los namespaces `common`, `clinical`, `evaluation` y `nosology`.
* **Variantes Regionales Implementadas:**
  - `es-EC`: Español (Ecuador) con terminología y normativas GPC del MSP Ecuador.
  - `es-PE`: Español (Perú) con nomenclatura NTS MINSA y exámenes auxiliares.
  - `en-US`: Inglés (Internacional) para publicaciones biomédicas según estándares de la OMS/PAHO.
* **Adaptador Nosológico Contextual:** Homologa códigos y guías de referencia para patologías prevalentes entre CIE-10 (Ecuador/Perú) y CIE-11 (OMS Global), incluyendo cobertura para apendicitis aguda, neumonía comunitaria, cetoacidosis diabética y preeclampsia severa.

### 8.11 Observabilidad Forense de Usuario Real (RUM + OpenTelemetry Context)
* **Implementación:** `src/core/observability/telemetry.ts`, `httpClient.ts` y arranque en `main.tsx`.
* **Monitoreo de Core Web Vitals en Cliente:** Captura continua de LCP, FID, CLS, INP y TTFB con calificación cualitativa automatizada (`good`, `needs-improvement`, `poor`).
* **Captura de Metadatos de Dispositivo y Red:** Registro de `tenantId`, `locale`, `route`, tipo de red efectiva (`navigator.connection.effectiveType`), memoria física (`deviceMemory`), concurrencia (`hardwareConcurrency`) y estado de conectividad (`isOnline`).
* **Buffer Rotativo y Volcado Seguro:** Registro de excepciones no capturadas (`window.onerror`) y rechazos de promesas (`unhandledrejection`), con volcado atómico mediante `navigator.sendBeacon` o `fetch(..., { keepalive: true })` en eventos de ciclo de vida (`visibilitychange`, `pagehide`).
* **Propagación Distribuida:** Inyección obligatoria de cabeceras de trazabilidad `X-Request-ID` y W3C `traceparent` (`00-{traceId}-{spanId}-01`) en cada solicitud de `httpClient`, permitiendo correlacionar trazas de frontend con el backend y las métricas OpenTelemetry de FastAPI.

### 8.12 Motor Clínico Universal de Renderizado Markdown (AST Pipeline)
* **Implementación:** `src/core/ui/ClinicalMarkdownRenderer.tsx`, `src/core/ui/index.ts`, `StreamingMarkdownViewer.tsx`, `FeedbackCard.tsx`, `PhaseFeedbackCard.tsx` y suite unitaria en `src/__tests__/ClinicalMarkdownRenderer.test.tsx`.
* **Causa Raíz y Erradicación de Expresiones Regulares Frágiles:** Anteriormente, el procesamiento de retroalimentación diagnóstica dependía de reemplazos frágiles mediante regex (`replace(/\*\*(.*?)\*\*/g)` o `dangerouslySetInnerHTML`), lo que provocaba renderizados rotos ante tablas GPC, listas anidadas o texto en streaming.
* **Pipeline Oficial de Compilación AST:** Basado en `react-markdown` y `remark-gfm`, transformando la sintaxis Markdown en un árbol de sintaxis abstracta (*Abstract Syntax Tree*) con renderizado tipado de componentes React.
* **Modos de Visualización Clínica:**
  - `standard`: Espaciado balanceado para tarjetas de retroalimentación formativa y dictamen global.
  - `dense`: Interlineado y márgenes compactos para inspección rápida en pantallas divididas (*split-screen*).
  - `academic`: Tipografía sobria optimizada para dosieres de investigación, citas de normativa MSP y debriefing socrático.
* **Conformidad Estricta de Diseño:** Erradicación total de emojis, sanitización contra inyecciones XSS y renderizado nativo de tablas clínicas con bordes sutiles en `#e2e8f0` y encabezados en `#f8fafc`.

### 8.13 Hardening de Seguridad, Ciclo de Vida JWT y Deep-Linking de Rutas Protegidas
* **Implementación:** `src/modules/auth/components/ProtectedRoute.tsx`, `src/modules/auth/pages/Login.tsx`, `src/modules/auth/pages/Register.tsx`, `src/core/http/httpClient.ts` y `src/context/AuthContext.tsx`.
* **Preservación Integral de Destino (Deep-Linking):** Saneador `sanitizeRedirectUrl` que reconstruye de forma atómica `pathname + search + hash` desde `location.state.from`, garantizando que al autenticarse, cualquier rol con permisos (alumnos, docentes o administradores) acceda directamente al caso clínico específico solicitado (ej. `/cases/case_preeclampsia_01?view=eval`).
* **Protección contra Open Redirect (CWE-601):** Validación estricta que neutraliza URLs externas maliciosas (`//sitio-malicioso.com` o esquemas con protocolo), degradando defensivamente a rutas locales seguras.
* **Manejo Desacoplado de Expiración de Token (401 Unauthorized):** `httpClient.ts` intercepta códigos HTTP 401 en llamadas protegidas de la API y emite el evento DOM `ateneo:unauthorized`. `AuthContext` escucha el evento, purga la sesión caducada en Zustand y almacenamiento local, y `ProtectedRoute` guía al usuario hacia `/login` preservando su ubicación activa para re-autenticación fluida sin pérdida de estado.
* **Resolución Limpia de Rechazos RBAC (403 Forbidden):** Eliminación de navegaciones contradictorias montadas dentro de alertas. `ProtectedRoute` renderiza una vista de acceso denegado sobria con icono plano `ShieldAlert` (sin envoltorios decorativos) y enlace de retorno seguro a su espacio asignado.
* **Guardia Pre-Autenticado:** `Login.tsx` y `Register.tsx` detectan sesiones vivas y redirigen inmediatamente al usuario a su panel correspondiente, evitando vistas de formulario redundantes.

### 8.14 Simulador Hospitalario 3D y Entorno Inmersivo WebGL (R3F + Drei + GLB)
* **Implementación:** `src/modules/spatial/pages/Hospital3DPage.tsx`, `HospitalWardScene.tsx`, `CharacterController.tsx`, `BedInteractionBadge.tsx`, `ClinicalBedsideTablet.tsx`, `useSpatialStore.ts` y suite en `src/__tests__/SpatialHospitalMaster.test.tsx`.
* **Renderizado WebGL de Alta Fidelidad:**
  - Integración de `@react-three/fiber` y `@react-three/drei` con carga optimizada del activo binario `hospital_ward.glb` (3.06 MB compilado con compresión Draco/Meshopt).
  - Materiales con sombreado PBR fotorrealista (vinilo de suelo cerámico reflectante, friso sanitario con guardacamillas de acero inoxidable, monitores de telemetría médica y cortinas divisorias plisadas).
  - Iluminación equilibrada hospitalaria: `ambientLight` (1.1), `hemisphereLight` (0.65), `directionalLight` con sombras duras filtradas por mapa de $2048 \times 2048$, entorno de radiación `city` para reflejos metálicos y `<ContactShadows />` suaves en el suelo.
* **Cinemática en Primera Persona:**
  - Controlador cinemático desacoplado `CharacterController.tsx` con navegación fluida WASD / flechas, aceleración con `Shift`, orientación angular con ratón (sensibilidad $\kappa = 0.003\,\text{rad/px}$, pitch limitado a $[-\pi/3, \pi/3]$) y límites perimétricos herméticos $(-10.5 \le X \le 10.5$, $-7.8 \le Z \le 7.8$).
  - Cámara inicial en la entrada Oeste del pabellón (`[-9.2, 1.68, 0]`, orientación `yaw = -Math.PI / 2`) con vista directa al corredor central.
* **Micro-Tarjetas Diegéticas y Tableta de Cabecera:**
  - Micro-tarjetas proyectadas en espacio tridimensional mediante `<Html>` (`BedInteractionBadge.tsx`) con diseño reactivo compacto (`Cama N` + estado `CÓDIGO ROJO` / `En Evaluación`) y expansión contextual al detectar proximidad euclidiana ($r \le 2.8\,\text{m}$).
  - Tableta clínica modal de cabecera (`ClinicalBedsideTablet.tsx`) con telemetría en tiempo real (FC, PA, FR, $\text{SpO}_2$, temperatura axilar), caso clínico normativo y enlace directo de resolución diagnóstica hacia `/cases/:caseId`.
* **Detalle Completo de Arquitectura:** Especificado en [ARQUITECTURA_SIMULADOR_HOSPITALARIO_3D_Y_PIPELINE_BLENDER.md](./ARQUITECTURA_SIMULADOR_HOSPITALARIO_3D_Y_PIPELINE_BLENDER.md).

---

## 9. Validación y Verificación Automatizada (100% PASS)

La totalidad de los módulos, controladores de dominio y contratos arquitectónicos fueron certificados mediante la batería completa de pruebas unitarias y de integración en Vitest:

### 9.1 Batería Unitaria y de Integración (Vitest 5 + RTL)
```text
 [PASS] src/__tests__/ClinicalMarkdownRenderer.test.tsx (9 tests)
 [PASS] src/__tests__/Login.test.jsx (8 tests)
 [PASS] src/__tests__/AteneoRealtimeCollab.test.jsx (7 tests)
 [PASS] src/__tests__/DicomStudyViewer.test.jsx (7 tests)
 [PASS] src/__tests__/OsceCircuit.test.tsx (6 tests)
 [PASS] src/__tests__/OfflineSync.test.tsx (6 tests)
 [PASS] src/__tests__/TelemetryRum.test.tsx (6 tests)
 [PASS] src/__tests__/client.test.js (7 tests)
 [PASS] src/__tests__/FeedbackCard.test.jsx (8 tests)
 [PASS] src/__tests__/SocraticDebrief.test.jsx (10 tests)
 [PASS] src/__tests__/ClinicalStudyViewer.test.jsx (5 tests)
 [PASS] src/__tests__/Register.test.jsx (5 tests)
 [PASS] src/__tests__/WebRtcAudioRoom.test.tsx (5 tests)
 [PASS] src/__tests__/I18nNosology.test.tsx (5 tests)
 [PASS] src/__tests__/ThemeProvider.test.tsx (5 tests)
 [PASS] src/__tests__/ProtectedRoute.test.jsx (4 tests)
 [PASS] src/__tests__/PhaseFeedbackCard.test.jsx (4 tests)
 [PASS] src/__tests__/AdminDashboard.test.jsx (3 tests)
 [PASS] src/__tests__/CoordinatorAnalytics.test.jsx (2 tests)
 [PASS] src/__tests__/KnowledgeSpaceGraph.test.jsx (3 tests)
 [PASS] src/__tests__/AdaptiveNextCase.test.jsx (3 tests)
 [PASS] src/__tests__/VoiceInputButton.test.jsx (3 tests)
 [PASS] src/__tests__/ImageUploadZone.test.jsx (3 tests)
 [PASS] src/__tests__/SkillRadarChart.test.jsx (2 tests)
 [PASS] src/__tests__/LearningTelemetry.test.ts (3 tests)
 [PASS] src/__tests__/AuthStore.test.ts (2 tests)
 [PASS] src/__tests__/casesContract.test.ts (1 test)
 ... (y 19 suites adicionales: SpatialHospitalMaster, SpatialDoctorCharacter, AnatomyStudio, Gamification, ClinicalCaseSessionStore, Library, etc.)

 Test Files  46 passed (46)
      Tests  223 passed (223)
     Status  100% PASS
```

* **Compilación de Producción PWA:** `npm run build` completado limpiamente con Vite PWA (`dist/sw.js`) y precache activo.
* **Tipado Estricto (TypeScript 5):** `tsc --noEmit` con 0 errores en la totalidad del código fuente.

