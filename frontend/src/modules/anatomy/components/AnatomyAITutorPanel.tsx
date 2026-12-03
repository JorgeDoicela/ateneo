import React, { useEffect, useRef, useState } from 'react';
import { Send, Mic, MicOff, Loader2, BookOpen, BrainCircuit } from 'lucide-react';
import { useAnatomyStore } from '../store/useAnatomyStore';
import { ORGAN_REGISTRY } from '../data/organRegistry';
import { streamAnatomyTutorTurn } from '../api/anatomyApi';
import type { AnatomyChatMessage } from '../types/anatomy';
import { ClinicalMarkdownRenderer } from '../../../core/ui/ClinicalMarkdownRenderer';
import { useVoiceRecognition } from '../../../hooks/useVoiceRecognition';

interface AnatomyAITutorPanelProps {
  onQuestionSent?: (question: string) => void;
}

export const AnatomyAITutorPanel: React.FC<AnatomyAITutorPanelProps> = ({
  onQuestionSent,
}) => {
  const activeOrganId = useAnatomyStore((s) => s.activeOrganId);
  const selectedStructureId = useAnatomyStore((s) => s.selectedStructureId);
  const pathologyMode = useAnatomyStore((s) => s.pathologyMode);
  const bpm = useAnatomyStore((s) => s.bpm);
  const respiratoryRate = useAnatomyStore((s) => s.respiratoryRate);
  const cutawayActive = useAnatomyStore((s) => s.cutawayActive);
  const explodeAmount = useAnatomyStore((s) => s.explodeAmount);
  const socraticMode = useAnatomyStore((s) => s.socraticMode);
  const toggleSocraticMode = useAnatomyStore((s) => s.toggleSocraticMode);
  const applyDirectives = useAnatomyStore((s) => s.applyDirectives);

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

  const scrollRef = useRef<HTMLDivElement | null>(null);
  const abortRef = useRef<AbortController | null>(null);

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
  const quickSuggestions = selectedStruct?.suggestedQuestions ?? organ.defaultSuggestions;

  const sendQuestion = async (rawQuestion: string) => {
    const question = rawQuestion.trim();
    if (!question || isStreaming) return;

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

    const historyForApi = messages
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
                    isStreaming: false,
                  }
                : m
            )
          );
          setIsStreaming(false);
        },
        onError: (err) => {
          setErrorMsg(err.message);
          setMessages((prev) => prev.filter((m) => m.id !== assistantId));
          setIsStreaming(false);
        },
      },
      controller.signal
    );
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    void sendQuestion(inputValue);
  };

  return (
    <div className="flex flex-col flex-1 h-full min-h-[300px]">
      {/* Barra de modo pedagógico: Directo vs. Socrático Espacial */}
      <div className="flex items-center justify-between gap-2 pb-2.5 mb-2.5 border-b border-slate-200/60 text-xs">
        <span className="text-slate-500">
          Andamiaje espacial bidireccional activo ({organ.shortName})
        </span>
        <button
          type="button"
          onClick={toggleSocraticMode}
          title="El Modo Socrático guía con preguntas progresivas sin entregar la respuesta de inmediato"
          className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full border text-[11px] font-medium backdrop-blur-sm transition-colors cursor-pointer ${
            socraticMode
              ? 'bg-indigo-50/75 border-indigo-300/80 text-indigo-700 font-semibold'
              : 'bg-white/40 border-slate-200/60 text-slate-600 hover:bg-white/75 hover:border-blue-300 hover:text-[#0b57d0]'
          }`}
        >
          <BrainCircuit className="w-3.5 h-3.5" />
          <span>{socraticMode ? 'Modo Socrático: Activo' : 'Modo Socrático'}</span>
        </button>
      </div>

      {/* Historial de tutoría */}
      <div
        ref={scrollRef}
        className="flex-1 min-h-0 overflow-y-auto pr-1 space-y-3 mb-3"
      >
        {messages.map((msg) => (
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
                  : 'bg-white/55 backdrop-blur-md text-slate-800 border border-white/75 shadow-xs'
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
                  {msg.citation && (
                    <div className="pt-2 mt-2 border-t border-slate-200/80 flex items-center gap-1.5 text-[11px] text-indigo-700 font-medium">
                      <BookOpen className="w-3.5 h-3.5 shrink-0" />
                      <span>
                        Referencia: {msg.citation.guia} (p. {msg.citation.pagina})
                      </span>
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        ))}
      </div>

      {/* Sugerencias rápidas contextuales */}
      <div className="flex flex-wrap gap-1.5 mb-2.5">
        {quickSuggestions.map((q) => (
          <button
            key={q}
            type="button"
            disabled={isStreaming}
            onClick={() => void sendQuestion(q)}
            className="text-left text-[11px] px-3 py-1.5 rounded-full border border-slate-200/60 bg-white/40 backdrop-blur-sm hover:bg-white/80 hover:border-blue-300 hover:text-[#0b57d0] text-slate-600 transition-colors cursor-pointer disabled:opacity-50"
          >
            {q}
          </button>
        ))}
      </div>

      {errorMsg && (
        <p className="text-xs text-red-600 mb-2" role="alert">
          {errorMsg}
        </p>
      )}

      {/* Entrada de consulta + voz */}
      <form onSubmit={handleSubmit} className="flex items-center gap-2">
        <div className="flex-1 flex items-center gap-2 bg-white/50 backdrop-blur-md rounded-full px-4 py-2 border border-slate-200/60 focus-within:bg-white/90 focus-within:border-blue-500 focus-within:ring-2 focus-within:ring-blue-500/20 transition-all">
          <input
            type="text"
            value={inputValue}
            onChange={(e) => setInputValue(e.target.value)}
            placeholder={
              selectedStruct
                ? `Pregunta sobre ${selectedStruct.name}...`
                : `Pregunta sobre ${organ.name.toLowerCase()} o correlación GPC...`
            }
            disabled={isStreaming}
            className="flex-1 bg-transparent text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none"
          />
          {voiceSupported && (
            <button
              type="button"
              onClick={handleToggleVoice}
              title={isRecording ? 'Detener dictado' : 'Dictar pregunta por voz'}
              className={`p-1.5 rounded-full transition-colors cursor-pointer ${
                isRecording
                  ? 'text-red-600 animate-pulse'
                  : 'text-slate-500 hover:text-[#0b57d0]'
              }`}
            >
              {isRecording ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
            </button>
          )}
        </div>

        <button
          type="submit"
          disabled={isStreaming || !inputValue.trim()}
          className="py-2.5 px-5 bg-gradient-to-r from-cyan-600 via-blue-600 to-indigo-600 hover:from-cyan-700 hover:via-blue-700 hover:to-indigo-700 text-white font-medium text-xs rounded-full transition-all shadow-sm shadow-blue-500/20 disabled:opacity-60 disabled:saturate-75 flex items-center gap-1.5 cursor-pointer shrink-0"
        >
          {isStreaming ? (
            <Loader2 className="w-4 h-4 animate-spin" />
          ) : (
            <Send className="w-4 h-4" />
          )}
          <span className="hidden sm:inline">Consultar</span>
        </button>
      </form>
    </div>
  );
};

export default AnatomyAITutorPanel;
