export type OrganId = 'heart' | 'lungs';

export type HeartLayerKey =
  | 'myocardium'
  | 'chambers'
  | 'vessels'
  | 'coronaries'
  | 'valves'
  | 'conduction';

export type LungsLayerKey =
  | 'right_lung'
  | 'left_lung'
  | 'airways'
  | 'vessels'
  | 'mechanics'
  | 'pleura';

export type AnatomyLayerKey = HeartLayerKey | LungsLayerKey;

export type PathologyMode =
  | 'normal'
  | 'iam_anterior'
  | 'hvi'
  | 'valvulopatia_aortica'
  | 'nac_lobar'
  | 'tb_apical'
  | 'epoc_obstructivo'
  | 'neumotorax_der';

export type AnatomyStudioTab = 'tutor' | 'quiz';
export type AnatomyKnowledgeMode = 'auto' | 'anatomy_only' | 'gpc_rag';

export type AuscultationSoundType =
  | 'vesicular'
  | 'crackles'
  | 'wheeze'
  | 'diminished';

export interface SpatialDirective {
  action:
    | 'focus_structure'
    | 'set_cutaway'
    | 'set_bpm'
    | 'set_rr'
    | 'set_pathology'
    | 'toggle_layer'
    | 'set_explode'
    | 'set_isolate';
  target?: string | null;
  value?: number | boolean | string | null;
}

export interface RadiologyCorrelation {
  projection: string;
  region: string;
  silhouetteSign: string;
  typicalFinding: string;
}

export interface AnatomicalStructureInfo {
  id: string;
  name: string;
  latinName: string;
  layer: string;
  summary: string;
  hemodynamics: string;
  bloodSupply: string;
  clinicalCorrelation: string;
  suggestedQuestions: string[];
  radiology?: RadiologyCorrelation;
  auscultationZone?: string;
}

export interface PathologyPresetInfo {
  id: PathologyMode;
  label: string;
  shortLabel: string;
  defaultRate: number;
  clinicalSummary: string;
  affectedStructures: string[];
  stElevation?: boolean;
  ventilatoryPattern?: 'normal' | 'restrictive' | 'obstructive' | 'collapse';
  spo2?: number;
  auscultationSound?: AuscultationSoundType;
}

export interface OrganRegistryEntry {
  id: OrganId;
  name: string;
  shortName: string;
  subtitle: string;
  modelUrl: string;
  sourceAttribution: string;
  monitorType: 'ecg' | 'spirometry';
  rateLabel: string;
  rateUnit: string;
  rateMin: number;
  rateMax: number;
  defaultRate: number;
  layerOrder: string[];
  layerLabels: Record<string, string>;
  defaultLayers: Record<string, boolean>;
  meshToLayer: Record<string, string>;
  explodeVectors: Record<string, [number, number, number]>;
  cutawayMeshes: string[];
  xrayMeshes: string[];
  structures: AnatomicalStructureInfo[];
  structureMap: Record<string, AnatomicalStructureInfo>;
  pathologies: PathologyPresetInfo[];
  defaultSuggestions: string[];
  welcomeMessage: string;
}

export type AnatomyQuizDifficulty = 'Básico' | 'Intermedio' | 'Avanzado';
export type AnatomyQuizMode = 'curated' | 'ai_generated';

export interface AnatomyEngineStatus {
  llm_configured: boolean;
  provider: string;
  primary_model: string | null;
  active_model: string | null;
  circuit_status: string;
  rag_available: boolean;
}

export interface AnatomyChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  citation?: { guia: string; pagina: number };
  directives?: SpatialDirective[];
  inferenceMode?: 'llm_rag' | 'llm_only' | 'deterministic_fallback';
  evidenceSourceType?: 'gpc_ecuador' | 'clinical_anatomy';
  fallbackReason?: string | null;
  fallbackOccurred?: boolean;
  modelUsed?: string | null;
  isStreaming?: boolean;
}

export interface AnatomyQuizQuestion {
  question_id: string;
  organ_id: string;
  clinical_vignette: string;
  prompt: string;
  hint: string;
  difficulty: AnatomyQuizDifficulty;
  gpc_reference: string;
  evidence_source_type?: 'gpc_ecuador' | 'clinical_anatomy';
  source_type?: AnatomyQuizMode;
  requires_internal_view?: boolean;
  bank_size?: number;
  model_used?: string | null;
}

export interface AnatomyQuizEvaluation {
  is_structure_correct: boolean;
  score: number;
  spatial_score?: number;
  reasoning_score?: number | null;
  reasoning_evaluated?: boolean;
  evaluation_mode?: 'llm_rubric' | 'spatial_only' | 'spatial_only_llm_unavailable';
  model_used?: string | null;
  expected_structure_id: string;
  expected_structure_name: string;
  selected_structure_name: string;
  feedback: string;
  strengths?: string[];
  omissions?: string[];
  clinical_pearl: string;
  gpc_citation: string;
  gpc_excerpt?: string | null;
  xp_awarded: number;
  xp_persisted?: boolean;
  attempt_id?: string | null;
  directives: SpatialDirective[];
}

export interface AnatomyTelemetryEventPayload {
  session_id: string;
  organ_id: OrganId;
  event_type:
    | 'session_start'
    | 'organ_switch'
    | 'structure_select'
    | 'structure_dwell'
    | 'explode_change'
    | 'isolate_toggle'
    | 'cutaway_toggle'
    | 'xray_toggle'
    | 'pathology_change'
    | 'auscultation_toggle'
    | 'tutor_question'
    | 'quiz_attempt';
  structure_id?: string | null;
  explode_amount: number;
  cutaway_active: boolean;
  isolate_active: boolean;
  pathology_mode: PathologyMode;
  socratic_mode: boolean;
  dwell_ms?: number | null;
  is_correct?: boolean | null;
  score?: number | null;
  metadata?: Record<string, unknown>;
}
