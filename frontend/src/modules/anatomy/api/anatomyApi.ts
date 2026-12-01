import { getBaseApiUrl, getAuthHeaders, httpClient } from '../../../core/http/httpClient';
import type {
  AnatomyQuizEvaluation,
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
  history: Array<{ role: 'user' | 'assistant'; content: string }>;
}

export interface AnatomyStreamCallbacks {
  onToken: (token: string) => void;
  onDirectives?: (directives: SpatialDirective[]) => void;
  onComplete: (
    fullText: string,
    metadata?: { citation?: { guia: string; pagina: number }; directives?: SpatialDirective[] }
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
        if (parsed.done && parsed.cita_normativa) {
          citation = parsed.cita_normativa;
        }
      }
    }

    callbacks.onComplete(accumulated, {
      citation,
      directives: collectedDirectives,
    });
  } catch (err: unknown) {
    if (err instanceof Error && err.name === 'AbortError') return;
    callbacks.onError(err instanceof Error ? err : new Error(String(err)));
  }
}

export async function generateAnatomyQuizQuestion(
  organId: OrganId,
  excludeIds: string[]
): Promise<AnatomyQuizQuestion> {
  const { data } = await httpClient.post<AnatomyQuizQuestion>('/api/anatomy/quiz/generate', {
    organ_id: organId,
    exclude_ids: excludeIds,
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
