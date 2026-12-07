import { getBaseApiUrl, getAuthHeaders, httpClient } from '../../../core/http/httpClient';
import type {
  AnatomyEngineStatus,
  AnatomyKnowledgeMode,
  AnatomyQuizDifficulty,
  AnatomyQuizEvaluation,
  AnatomyQuizMode,
  AnatomyQuizQuestion,
  AnatomyTelemetryEventPayload,
  OrganId,
  PathologyMode,
  SpatialDirective,
} from '../types/anatomy';

export interface AnatomyTutorStreamRequest {
  organ_id: OrganId;
  question: string;
  selected_structure_id: string | null;
  pathology_mode: PathologyMode;
  bpm: number;
  respiratory_rate: number;
  cutaway_active: boolean;
  explode_amount: number;
  socratic_mode: boolean;
  knowledge_mode?: AnatomyKnowledgeMode;
  history: Array<{ role: 'user' | 'assistant'; content: string }>;
}

export interface AnatomyStreamCallbacks {
  onToken: (token: string) => void;
  onDirectives?: (directives: SpatialDirective[]) => void;
  onComplete: (
    fullText: string,
    metadata?: {
      citation?: { guia: string; pagina: number };
      directives?: SpatialDirective[];
      inferenceMode?: 'llm_rag' | 'llm_only' | 'deterministic_fallback';
      evidenceSourceType?: 'gpc_ecuador' | 'clinical_anatomy';
      fallbackReason?: string | null;
      fallbackOccurred?: boolean;
      modelUsed?: string | null;
    }
  ) => void;
  onError: (error: Error) => void;
}

interface RawAnatomyStreamEvent {
  event?: string;
  token?: string;
  directives?: SpatialDirective[];
  done?: boolean;
  error?: string;
  cita_normativa?: { guia: string; pagina: number };
  inference_mode?: 'llm_rag' | 'llm_only' | 'deterministic_fallback';
  evidence_source_type?: 'gpc_ecuador' | 'clinical_anatomy';
  fallback_reason?: string | null;
  fallback_occurred?: boolean;
  model_used?: string | null;
}

export async function getAnatomyEngineStatus(): Promise<AnatomyEngineStatus> {
  const { data } = await httpClient.get<AnatomyEngineStatus>('/api/anatomy/status');
  return data;
}

export async function streamAnatomyTutorTurn(
  payload: AnatomyTutorStreamRequest,
  callbacks: AnatomyStreamCallbacks,
  signal?: AbortSignal
): Promise<void> {
  const url = `${getBaseApiUrl()}/api/anatomy/tutor/stream`;
  const headers = getAuthHeaders({
    'Content-Type': 'application/json',
    Accept: 'text/event-stream',
  });

  try {
    const response = await fetch(url, {
      method: 'POST',
      headers,
      body: JSON.stringify(payload),
      signal,
    });

    if (!response.ok) {
      const errBody = await response.json().catch(() => ({}));
      const msg = (errBody as { detail?: string }).detail || `Error HTTP ${response.status}`;
      throw new Error(msg);
    }

    if (!response.body) {
      throw new Error('El servidor no devolvió un flujo SSE legible.');
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder('utf-8');
    let accumulated = '';
    let buffer = '';
    let collectedDirectives: SpatialDirective[] = [];
    let citation: { guia: string; pagina: number } | undefined;
    let inferenceMode: 'llm_rag' | 'llm_only' | 'deterministic_fallback' | undefined;
    let evidenceSourceType: 'gpc_ecuador' | 'clinical_anatomy' | undefined;
    let fallbackReason: string | null | undefined;
    let fallbackOccurred: boolean | undefined;
    let modelUsed: string | null | undefined;

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split('\n');
      buffer = lines.pop() || '';

      for (const line of lines) {
        const trimmed = line.trim();
        if (!trimmed.startsWith('data:')) continue;
        const jsonPart = trimmed.replace(/^data:\s*/, '');
        let parsed: RawAnatomyStreamEvent;
        try {
          parsed = JSON.parse(jsonPart) as RawAnatomyStreamEvent;
        } catch {
          // Ignorar fragmentos parciales
          continue;
        }
        if (parsed.token) {
          accumulated += parsed.token;
          callbacks.onToken(parsed.token);
        }
        if (parsed.event === 'directives' && Array.isArray(parsed.directives)) {
          collectedDirectives = parsed.directives;
          callbacks.onDirectives?.(parsed.directives);
        }
        if (parsed.error) {
          throw new Error(parsed.error);
        }
        if (parsed.done) {
          if (parsed.cita_normativa) {
            citation = parsed.cita_normativa;
          }
          if (parsed.inference_mode) {
            inferenceMode = parsed.inference_mode;
          }
          if (parsed.evidence_source_type) {
            evidenceSourceType = parsed.evidence_source_type;
          }
          if (parsed.fallback_reason !== undefined) {
            fallbackReason = parsed.fallback_reason;
          }
          if (parsed.fallback_occurred !== undefined) {
            fallbackOccurred = parsed.fallback_occurred;
          }
          if (parsed.model_used !== undefined) {
            modelUsed = parsed.model_used;
          }
        }
      }
    }

    callbacks.onComplete(accumulated, {
      citation,
      directives: collectedDirectives,
      inferenceMode,
      evidenceSourceType,
      fallbackReason,
      fallbackOccurred,
      modelUsed,
    });
  } catch (err: unknown) {
    if (err instanceof Error && err.name === 'AbortError') return;
    callbacks.onError(err instanceof Error ? err : new Error(String(err)));
  }
}

export async function generateAnatomyQuizQuestion(
  organId: OrganId,
  excludeIds: string[],
  options?: {
    difficulty?: AnatomyQuizDifficulty | null;
    mode?: AnatomyQuizMode;
  }
): Promise<AnatomyQuizQuestion> {
  const { data } = await httpClient.post<AnatomyQuizQuestion>('/api/anatomy/quiz/generate', {
    organ_id: organId,
    exclude_ids: excludeIds,
    difficulty: options?.difficulty ?? null,
    mode: options?.mode ?? 'curated',
  });
  return data;
}

export async function evaluateAnatomyQuizAnswer(payload: {
  organ_id: OrganId;
  question_id: string;
  selected_structure_id: string;
  student_explanation: string;
}): Promise<AnatomyQuizEvaluation> {
  const { data } = await httpClient.post<AnatomyQuizEvaluation>(
    '/api/anatomy/quiz/evaluate',
    payload
  );
  return data;
}

export async function sendAnatomyTelemetryBatch(
  events: AnatomyTelemetryEventPayload[]
): Promise<void> {
  if (events.length === 0) return;
  try {
    await httpClient.post('/api/anatomy/telemetry', { events });
  } catch {
    // La telemetría de investigación nunca debe interrumpir la sesión clínica del estudiante
  }
}
