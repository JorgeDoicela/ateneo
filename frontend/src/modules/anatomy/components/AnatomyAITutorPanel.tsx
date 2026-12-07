import React, { useCallback, useEffect, useRef, useState } from 'react';
import { useAnatomyStore } from '../store/useAnatomyStore';
import { ORGAN_REGISTRY } from '../data/organRegistry';
import {
  getAnatomyEngineStatus,
  streamAnatomyTutorTurn,
} from '../api/anatomyApi';
import type {
  AnatomyChatMessage,
  AnatomyEngineStatus,
  AnatomyKnowledgeMode,
  SpatialDirective,
} from '../types/anatomy';
import { ClinicalMarkdownRenderer } from '../../../core/ui/ClinicalMarkdownRenderer';
import { useVoiceRecognition } from '../../../hooks/useVoiceRecognition';

export interface TutorTurnTelemetry {
  questionLength: number;
  inferenceMode?: 'llm_rag' | 'llm_only' | 'deterministic_fallback';
  modelUsed?: string | null;
  directivesCount: number;
  gpcCited: boolean;
  socraticMode: boolean;
  latencyMs: number;
}

interface AnatomyAITutorPanelProps {
  onQuestionSent?: (question: string) => void;
  onTurnCompleted?: (telemetry: TutorTurnTelemetry) => void;
}

function describeDirective(
  dir: SpatialDirective,
  structureMap: Record<string, { name: string }>,
  pathologies: Array<{ id: string; shortLabel: string }>
): string | null {
  switch (dir.action) {
    case 'focus_structure': {
      const name = dir.target ? structureMap[dir.target]?.name ?? dir.target : null;
      return name ? `Enfoque: ${name}` : null;
    }
    case 'set_cutaway':
      return dir.value ? 'Corte transversal activo' : 'Corte desactivado';
    case 'set_explode':
      return typeof dir.value === 'number' && dir.value > 0
        ? `Despiece ${Math.round(dir.value * 100)}%`
        : 'Modelo ensamblado';
    case 'set_isolate':
      return dir.value ? 'Estructura aislada' : 'Vista completa';
    case 'set_bpm':
      return typeof dir.value === 'number' ? `FC ${Math.round(dir.value)} lpm` : null;
    case 'set_rr':
      return typeof dir.value === 'number' ? `FR ${Math.round(dir.value)} rpm` : null;
    case 'set_pathology': {
      const preset = pathologies.find((p) => p.id === dir.value);
      return preset ? `Escenario: ${preset.shortLabel}` : null;
    }
    default:
      return null;
  }
}

export const AnatomyAITutorPanel: React.FC<AnatomyAITutorPanelProps> = ({
  onQuestionSent,
  onTurnCompleted,
}) => {
  const activeOrganId = useAnatomyStore((s) => s.activeOrganId);
  const selectedStructureId = useAnatomyStore((s) => s.selectedStructureId);
  const pathologyMode = useAnatomyStore((s) => s.pathologyMode);
  const bpm = useAnatomyStore((s) => s.bpm);
  const respiratoryRate = useAnatomyStore((s) => s.respiratoryRate);
  const cutawayActive = useAnatomyStore((s) => s.cutawayActive);
  const explodeAmount = useAnatomyStore((s) => s.explodeAmount);
  const socraticMode = useAnatomyStore((s) => s.socraticMode);
  const knowledgeMode = useAnatomyStore((s) => s.knowledgeMode);
  const pendingTutorPrompt = useAnatomyStore((s) => s.pendingTutorPrompt);
  const toggleSocraticMode = useAnatomyStore((s) => s.toggleSocraticMode);
  const setKnowledgeMode = useAnatomyStore((s) => s.setKnowledgeMode);
  const applyDirectives = useAnatomyStore((s) => s.applyDirectives);
  const setPendingTutorPrompt = useAnatomyStore((s) => s.setPendingTutorPrompt);

  const organ = ORGAN_REGISTRY[activeOrganId];

  const [messages, setMessages] = useState<AnatomyChatMessage[]>([
    {
      id: `welcome-${activeOrganId}`,
      role: 'assistant',
      content: organ.welcomeMessage,
    },
  ]);
  const [inputValue, setInputValue] = useState('');
  const [isStreaming, setIsStreaming] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [engineStatus, setEngineStatus] = useState<AnatomyEngineStatus | null>(null);

  const scrollRef = useRef<HTMLDivElement | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const messagesRef = useRef<AnatomyChatMessage[]>(messages);
  messagesRef.current = messages;

  // Consultar estado real del motor IA + RAG al montar
  useEffect(() => {
    let active = true;
    getAnatomyEngineStatus()
      .then((status) => {
        if (active) setEngineStatus(status);
      })
      .catch(() => {
        // Silencioso si el endpoint no está disponible en pruebas aisladas
      });
    return () => {
      active = false;
    };
  }, []);

  // Reiniciar hilo contextual al cambiar de órgano
  useEffect(() => {
    abortRef.current?.abort();
    setIsStreaming(false);
    setErrorMsg(null);
    setMessages([
      {
        id: `welcome-${activeOrganId}`,
        role: 'assistant',
        content: ORGAN_REGISTRY[activeOrganId].welcomeMessage,
      },
    ]);
  }, [activeOrganId]);

  const {
    isRecording,
    isSupported: voiceSupported,
    startRecording,
    stopRecording,
  } = useVoiceRecognition({ lang: 'es-ES' });

  const handleToggleVoice = () => {
    if (isRecording) {
      stopRecording();
    } else {
      startRecording((text: string) => {
        setInputValue((prev) => (prev ? `${prev} ${text}` : text));
      });
    }
  };

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages]);

  useEffect(() => {
    return () => {
      abortRef.current?.abort();
    };
  }, []);

  const selectedStruct = selectedStructureId
    ? organ.structureMap[selectedStructureId]
    : null;
  const hasUserMessages = messages.some((m) => m.role === 'user');
  const quickSuggestions = selectedStruct?.suggestedQuestions ?? organ.defaultSuggestions;

  const sendQuestion = useCallback(
    async (rawQuestion: string) => {
      const question = rawQuestion.trim();
      if (!question || isStreaming) return;

      const startedAt = Date.now();
      setErrorMsg(null);
      setInputValue('');
      onQuestionSent?.(question);

      const userMsg: AnatomyChatMessage = {
        id: `user-${Date.now()}`,
        role: 'user',
        content: question,
      };
      const assistantId = `assistant-${Date.now() + 1}`;
      const assistantPlaceholder: AnatomyChatMessage = {
        id: assistantId,
        role: 'assistant',
        content: '',
        isStreaming: true,
      };

      const historyForApi = messagesRef.current
        .filter((m) => !m.id.startsWith('welcome-') && m.content.trim().length > 0)
        .slice(-6)
        .map((m) => ({ role: m.role, content: m.content }));

      setMessages((prev) => [...prev, userMsg, assistantPlaceholder]);
      setIsStreaming(true);

      abortRef.current?.abort();
      const controller = new AbortController();
      abortRef.current = controller;

      await streamAnatomyTutorTurn(
        {
          organ_id: activeOrganId,
          question,
          selected_structure_id: selectedStructureId,
          pathology_mode: pathologyMode,
          bpm,
          respiratory_rate: respiratoryRate,
          cutaway_active: cutawayActive,
          explode_amount: explodeAmount,
          socratic_mode: socraticMode,
          knowledge_mode: knowledgeMode,
          history: historyForApi,
        },
        {
          onToken: (token) => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId ? { ...m, content: m.content + token } : m
              )
            );
          },
          onDirectives: (directives) => {
            applyDirectives(directives);
          },
          onComplete: (fullText, meta) => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId
                  ? {
                      ...m,
                      content: fullText || m.content,
                      citation: meta?.citation,
                      directives: meta?.directives,
                      inferenceMode: meta?.inferenceMode,
                      evidenceSourceType: meta?.evidenceSourceType,
                      fallbackReason: meta?.fallbackReason,
                      fallbackOccurred: meta?.fallbackOccurred,
                      modelUsed: meta?.modelUsed,
                      isStreaming: false,
                    }
                  : m
              )
            );
            setIsStreaming(false);
            onTurnCompleted?.({
              questionLength: question.length,
              inferenceMode: meta?.inferenceMode,
              modelUsed: meta?.modelUsed,
              directivesCount: meta?.directives?.length ?? 0,
              gpcCited: Boolean(meta?.citation),
              socraticMode,
              latencyMs: Date.now() - startedAt,
            });
          },
          onError: (err) => {
            setErrorMsg(err.message);
            setMessages((prev) => prev.filter((m) => m.id !== assistantId));
            setIsStreaming(false);
          },
        },
        controller.signal
      );
    },
    [
      activeOrganId,
      applyDirectives,
      bpm,
      cutawayActive,
      explodeAmount,
      isStreaming,
      onQuestionSent,
      onTurnCompleted,
      pathologyMode,
      respiratoryRate,
      selectedStructureId,
      socraticMode,
      knowledgeMode,
    ]
  );

  // Consumir preguntas enviadas desde el puente de Práctica 3D ("Analizar en el Tutor IA")
  useEffect(() => {
    if (pendingTutorPrompt && !isStreaming) {
      const promptToSend = pendingTutorPrompt;
      setPendingTutorPrompt(null);
      void sendQuestion(promptToSend);
    }
  }, [pendingTutorPrompt, isStreaming, setPendingTutorPrompt, sendQuestion]);

  const handleResetChat = () => {
    abortRef.current?.abort();
    setIsStreaming(false);
    setErrorMsg(null);
    setMessages([
      {
        id: `welcome-${activeOrganId}-${Date.now()}`,
        role: 'assistant',
        content: organ.welcomeMessage,
      },
    ]);
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    void sendQuestion(inputValue);
  };

  const isLlmReady =
    engineStatus === null
      ? true
      : engineStatus.llm_configured && engineStatus.circuit_status !== 'EXHAUSTED';

  const statusTooltip = engineStatus
    ? engineStatus.llm_configured
      ? `Motor: ${engineStatus.active_model ?? engineStatus.primary_model ?? engineStatus.provider} • RAG: ${engineStatus.rag_available ? 'Activo' : 'No indexado'}`
      : 'API Key del proveedor LLM no configurada; operando en respaldo anatómico determinístico.'
    : 'Consultando estado del motor IA...';

  return (
    <div className="flex flex-col flex-1 h-full min-h-[300px]">
      {/* Barra superior sobria: Fuente (Auto / Anatomía / GPC) + Modo Socrático + Reinicio */}
      <div className="flex flex-wrap items-center justify-between gap-2 pb-2.5 mb-2.5 border-b border-slate-200/60 text-xs shrink-0">
        {!isLlmReady ? (
          <div
            className="flex items-center gap-1.5 text-amber-700 min-w-0"
            title={statusTooltip}
          >
            <span
              aria-hidden="true"
              className="w-2 h-2 rounded-full shrink-0 bg-amber-500"
            />
            <span className="truncate font-medium">Modo respaldo anatómico</span>
          </div>
        ) : (
          <div
            role="group"
            aria-label="Modo de conocimiento del tutor"
            className="inline-flex items-center rounded-full border border-slate-200/80 bg-white/60 p-0.5 text-[11px]"
          >
            {(
              [
                {
                  id: 'auto' as AnatomyKnowledgeMode,
                  label: 'Auto',
                  title: 'Híbrido selectivo: estudio anatómico libre + RAG GPC Ecuador cuando aplica',
                },
                {
                  id: 'anatomy_only' as AnatomyKnowledgeMode,
                  label: 'Anatomía',
                  title: 'Estudio independiente 3D + Tutor IA sin consultar RAG de GPC',
                },
                {
                  id: 'gpc_rag' as AnatomyKnowledgeMode,
                  label: 'GPC',
                  title: 'Correlación clínica activa contra ChromaDB v4 (GPC Ecuador)',
                },
              ]
            ).map((opt) => {
              const active = knowledgeMode === opt.id;
              return (
                <button
                  key={opt.id}
                  type="button"
                  onClick={() => setKnowledgeMode(opt.id)}
                  aria-pressed={active}
                  title={opt.title}
                  className={`px-2.5 py-0.5 rounded-full transition-colors cursor-pointer ${
                    active
                      ? 'bg-white text-[#0b57d0] font-semibold shadow-2xs'
                      : 'text-slate-600 hover:text-[#0b57d0] font-medium'
                  }`}
                >
                  {opt.label}
                </button>
              );
            })}
          </div>
        )}

        <div className="flex items-center gap-2 shrink-0">
          <button
            type="button"
            onClick={toggleSocraticMode}
            aria-pressed={socraticMode}
            title="El Modo Socrático guía con preguntas clínicas progresivas sin entregar la respuesta directa"
            className={`px-3 py-1 rounded-full border text-[11px] transition-colors cursor-pointer ${
              socraticMode
                ? 'border-[#0b57d0] text-[#0b57d0] font-semibold bg-white'
                : 'border-slate-200/80 text-slate-600 hover:border-blue-300 hover:text-[#0b57d0] bg-white/60 font-medium'
            }`}
          >
            {socraticMode ? 'Modo Socrático: Activo' : 'Modo Socrático'}
          </button>

          {hasUserMessages && (
            <button
              type="button"
              onClick={handleResetChat}
              disabled={isStreaming}
              title="Reiniciar conversación"
              aria-label="Reiniciar conversación"
              className="px-2.5 py-1 rounded-full text-[11px] font-medium text-slate-500 hover:text-[#0b57d0] transition-colors cursor-pointer disabled:opacity-40"
            >
              Reiniciar
            </button>
          )}
        </div>
      </div>

      {/* Historial de tutoría */}
      <div
        ref={scrollRef}
        className="flex-1 min-h-0 overflow-y-auto pr-1 space-y-3 mb-3"
      >
        {messages.map((msg) => {
          const directiveLabels =
            msg.directives
              ?.map((d) => describeDirective(d, organ.structureMap, organ.pathologies))
              .filter((label): label is string => Boolean(label)) ?? [];

          return (
            <div
              key={msg.id}
              className={`flex flex-col ${
                msg.role === 'user' ? 'items-end' : 'items-start'
              }`}
            >
              <div
                className={`max-w-[92%] rounded-[20px] px-4 py-3 text-sm leading-relaxed ${
                  msg.role === 'user'
                    ? 'bg-gradient-to-r from-cyan-600 via-blue-600 to-indigo-600 text-white shadow-sm shadow-blue-500/20'
                    : 'bg-white/80 backdrop-blur-md text-slate-800 border border-slate-200/60 shadow-2xs'
                }`}
              >
                {msg.role === 'user' ? (
                  <p>{msg.content}</p>
                ) : (
                  <div className="space-y-2">
                    <ClinicalMarkdownRenderer content={msg.content || '...'} />
                    {msg.isStreaming && (
                      <span className="inline-block w-2 h-4 bg-blue-600 animate-pulse align-middle" />
                    )}

                    {/* Acciones espaciales 3D ejecutadas por el tutor */}
                    {!msg.isStreaming && msg.directives && msg.directives.length > 0 && directiveLabels.length > 0 && (
                      <div className="pt-2 mt-2 border-t border-slate-200/70 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-600">
                        <span className="truncate">
                          Vista 3D: <strong className="text-slate-800">{directiveLabels.join(' • ')}</strong>
                        </span>
                        <button
                          type="button"
                          onClick={() => applyDirectives(msg.directives!)}
                          className="text-[#0b57d0] hover:underline font-medium shrink-0 cursor-pointer"
                        >
                          Reaplicar
                        </button>
                      </div>
                    )}

                    {msg.citation ? (
                      <div className="pt-2 mt-2 border-t border-slate-200/70 text-[11px] text-indigo-700 font-medium">
                        GPC Ecuador: {msg.citation.guia} (p. {msg.citation.pagina})
                      </div>
                    ) : (
                      !msg.isStreaming &&
                      msg.inferenceMode === 'llm_only' && (
                        <div className="pt-2 mt-2 border-t border-slate-200/70 text-[11px] text-slate-500 font-medium">
                          Fuente: Atlas Anatómico 3D + Tutor IA
                        </div>
                      )
                    )}

                    {!msg.isStreaming && msg.inferenceMode === 'deterministic_fallback' && (
                      <p className="text-[10px] text-amber-700 pt-1">
                        {msg.fallbackReason === 'llm_not_configured'
                          ? 'Respaldo anatómico curado (API Key de IA no configurada en el servidor)'
                          : 'Respaldo anatómico curado (motor IA temporalmente no disponible)'}
                      </p>
                    )}

                    {!msg.isStreaming &&
                      msg.modelUsed &&
                      msg.inferenceMode !== 'deterministic_fallback' && (
                        <p className="text-[10px] font-mono text-slate-400 pt-0.5">
                          {msg.modelUsed}
                          {msg.inferenceMode === 'llm_rag'
                            ? ' • RAG GPC Ecuador'
                            : ' • Atlas Clínico'}
                        </p>
                      )}
                  </div>
                )}
              </div>
            </div>
          );
        })}
      </div>

      {/* Sugerencias rápidas: solo en estado inicial; en conversación activa solo acceso contextual compacto */}
      {!hasUserMessages ? (
        <div className="flex flex-col gap-1.5 mb-2.5 shrink-0">
          {quickSuggestions.map((q) => (
            <button
              key={q}
              type="button"
              disabled={isStreaming}
              onClick={() => void sendQuestion(q)}
              className="text-left text-xs px-3.5 py-2 rounded-[14px] border border-slate-200/70 bg-white/75 hover:bg-white hover:border-blue-300 hover:text-[#0b57d0] text-slate-700 transition-colors cursor-pointer disabled:opacity-50"
            >
              {q}
            </button>
          ))}
        </div>
      ) : (
        selectedStruct && (
          <div className="mb-2 flex items-center justify-between gap-2 text-[11px] text-slate-500 shrink-0">
            <span className="truncate">
              Seleccionado: <strong className="text-slate-700">{selectedStruct.name}</strong>
            </span>
            <button
              type="button"
              disabled={isStreaming}
              onClick={() =>
                void sendQuestion(
                  `Explica la fisiología y correlación clínica de ${selectedStruct.name}.`
                )
              }
              className="text-[#0b57d0] hover:underline font-medium shrink-0 cursor-pointer disabled:opacity-50"
            >
              Consultar estructura
            </button>
          </div>
        )
      )}

      {errorMsg && (
        <p className="text-xs text-red-600 mb-2 shrink-0" role="alert">
          {errorMsg}
        </p>
      )}

      {/* Entrada de consulta + voz */}
      <form onSubmit={handleSubmit} className="flex items-center gap-2 shrink-0">
        <div className="flex-1 min-w-0 flex items-center gap-1.5 bg-white/80 backdrop-blur-md rounded-full px-3.5 py-2 border border-slate-200/80 focus-within:bg-white focus-within:border-[#0b57d0] focus-within:ring-2 focus-within:ring-blue-500/20 transition-all">
          <input
            type="text"
            value={inputValue}
            onChange={(e) => setInputValue(e.target.value)}
            placeholder={
              selectedStruct
                ? `Pregunta sobre ${selectedStruct.name}...`
                : 'Escribe tu pregunta clínica...'
            }
            disabled={isStreaming}
            className="flex-1 min-w-0 bg-transparent text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none"
          />
          {voiceSupported && (
            <button
              type="button"
              onClick={handleToggleVoice}
              title={isRecording ? 'Detener dictado' : 'Dictar pregunta por voz'}
              aria-label={isRecording ? 'Detener dictado' : 'Dictar pregunta por voz'}
              className={`px-2 py-0.5 rounded-full text-[11px] font-medium transition-colors cursor-pointer shrink-0 ${
                isRecording
                  ? 'text-red-600 animate-pulse'
                  : 'text-slate-500 hover:text-[#0b57d0]'
              }`}
            >
              {isRecording ? 'Detener' : 'Voz'}
            </button>
          )}
        </div>

        <button
          type="submit"
          disabled={isStreaming || !inputValue.trim()}
          className="py-2.5 px-5 bg-gradient-to-r from-cyan-600 via-blue-600 to-indigo-600 hover:from-cyan-700 hover:via-blue-700 hover:to-indigo-700 text-white font-medium text-xs rounded-full transition-all shadow-sm shadow-blue-500/20 disabled:opacity-60 disabled:saturate-75 cursor-pointer shrink-0"
        >
          {isStreaming ? 'Consultando...' : 'Consultar'}
        </button>
      </form>
    </div>
  );
};

export default AnatomyAITutorPanel;
