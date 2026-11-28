import React, { useEffect, useState } from 'react';
import {
  CheckCircle2,
  AlertCircle,
  RefreshCw,
  HelpCircle,
  Loader2,
  Award,
} from 'lucide-react';
import { useAnatomyStore } from '../store/useAnatomyStore';
import { ORGAN_REGISTRY } from '../data/organRegistry';
import {
  evaluateAnatomyQuizAnswer,
  generateAnatomyQuizQuestion,
} from '../api/anatomyApi';
import type {
  AnatomyQuizEvaluation,
  AnatomyQuizQuestion,
} from '../types/anatomy';

interface AnatomyQuizPanelProps {
  onQuizEvaluated?: (result: {
    questionId: string;
    selectedStructureId: string;
    isCorrect: boolean;
    score: number;
  }) => void;
}

export const AnatomyQuizPanel: React.FC<AnatomyQuizPanelProps> = ({
  onQuizEvaluated,
}) => {
  const activeOrganId = useAnatomyStore((s) => s.activeOrganId);
  const selectedStructureId = useAnatomyStore((s) => s.selectedStructureId);
  const setSelectedStructure = useAnatomyStore((s) => s.setSelectedStructure);
  const applyDirectives = useAnatomyStore((s) => s.applyDirectives);

  const organ = ORGAN_REGISTRY[activeOrganId];

  const [question, setQuestion] = useState<AnatomyQuizQuestion | null>(null);
  const [completedIds, setCompletedIds] = useState<string[]>([]);
  const [explanation, setExplanation] = useState('');
  const [showHint, setShowHint] = useState(false);
  const [evaluation, setEvaluation] = useState<AnatomyQuizEvaluation | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadNextQuestion = async (exclude: string[]) => {
    setIsLoading(true);
    setErrorMsg(null);
    setEvaluation(null);
    setExplanation('');
    setShowHint(false);
    setSelectedStructure(null);
    try {
      const q = await generateAnatomyQuizQuestion(activeOrganId, exclude);
      setQuestion(q);
    } catch (err: unknown) {
      setErrorMsg(
        err instanceof Error ? err.message : 'No se pudo cargar el reto anatómico.'
      );
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    setCompletedIds([]);
    void loadNextQuestion([]);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeOrganId]);

  const handleEvaluate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!question || !selectedStructureId || isSubmitting) return;

    setIsSubmitting(true);
    setErrorMsg(null);
    try {
      const result = await evaluateAnatomyQuizAnswer({
        organ_id: activeOrganId,
        question_id: question.question_id,
        selected_structure_id: selectedStructureId,
        student_explanation: explanation,
      });
      setEvaluation(result);
      setCompletedIds((prev) =>
        prev.includes(question.question_id) ? prev : [...prev, question.question_id]
      );
      onQuizEvaluated?.({
        questionId: question.question_id,
        selectedStructureId,
        isCorrect: result.is_structure_correct,
        score: result.score,
      });
      if (result.directives.length > 0) {
        applyDirectives(result.directives);
      }
    } catch (err: unknown) {
      setErrorMsg(
        err instanceof Error ? err.message : 'Error al evaluar tu selección anatómica.'
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  const selectedStruct = selectedStructureId
    ? organ.structureMap[selectedStructureId]
    : null;

  if (isLoading) {
    return (
      <div className="py-12 flex flex-col items-center justify-center text-slate-500 gap-2">
        <Loader2 className="w-6 h-6 text-[#0b57d0] animate-spin" />
        <span className="text-xs">Preparando reto clínico-anatómico...</span>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {errorMsg && (
        <div className="p-3 rounded-2xl bg-red-50 border border-red-200 text-xs text-red-700">
          {errorMsg}
        </div>
      )}

      {question && (
        <>
          <div className="space-y-2">
            <div className="flex items-center justify-between text-xs text-slate-500">
              <span className="font-semibold text-[#0b57d0] uppercase tracking-wide">
                Reto Clínico 3D • {organ.shortName} • {question.difficulty}
              </span>
              <button
                type="button"
                onClick={() => void loadNextQuestion(completedIds)}
                className="flex items-center gap-1 text-slate-600 hover:text-[#0b57d0] font-medium cursor-pointer"
              >
                <RefreshCw className="w-3.5 h-3.5" />
                <span>Otro reto</span>
              </button>
            </div>

            <p className="text-sm text-slate-800 leading-relaxed bg-[#f0f4f9] rounded-[20px] p-4 border border-slate-200/70">
              {question.clinical_vignette}
            </p>
            <p className="text-sm font-medium text-slate-900">{question.prompt}</p>
            <p className="text-[11px] text-slate-500">{question.gpc_reference}</p>
          </div>

          {!evaluation ? (
            <form onSubmit={handleEvaluate} className="space-y-3">
              <div className="p-3.5 rounded-[18px] border border-slate-200/80 bg-white flex items-center justify-between gap-2">
                <div className="text-xs">
                  <span className="text-slate-500 block">Estructura seleccionada en el 3D:</span>
                  <strong className="text-sm text-slate-900">
                    {selectedStruct
                      ? `${selectedStruct.name} (${selectedStruct.latinName})`
                      : `Ninguna — haz clic sobre el modelo 3D de ${organ.name.toLowerCase()}`}
                  </strong>
                </div>
                <button
                  type="button"
                  onClick={() => setShowHint((v) => !v)}
                  className="text-xs text-[#0b57d0] hover:underline flex items-center gap-1 shrink-0 cursor-pointer"
                >
                  <HelpCircle className="w-3.5 h-3.5" />
                  <span>Pista</span>
                </button>
              </div>

              {showHint && (
                <p className="text-xs text-amber-800 bg-amber-50 border border-amber-200 rounded-2xl px-3.5 py-2.5">
                  {question.hint}
                </p>
              )}

              <div>
                <label
                  htmlFor="anatomy-quiz-justification"
                  className="block text-xs font-medium text-slate-700 mb-1"
                >
                  Justificación clínica breve (opcional, aporta hasta 4/10 pts)
                </label>
                <textarea
                  id="anatomy-quiz-justification"
                  rows={3}
                  value={explanation}
                  onChange={(e) => setExplanation(e.target.value)}
                  placeholder="Explica la fisiopatología, hallazgo radiológico o territorio comprometido..."
                  className="w-full rounded-[16px] border border-slate-300 focus:border-[#0b57d0] focus:ring-2 focus:ring-blue-500/20 px-3.5 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none resize-none"
                />
              </div>

              <div className="flex justify-end">
                <button
                  type="submit"
                  disabled={!selectedStructureId || isSubmitting}
                  className="py-2.5 px-6 bg-gradient-to-r from-cyan-600 via-blue-600 to-indigo-600 hover:from-cyan-700 hover:via-blue-700 hover:to-indigo-700 text-white font-medium text-sm rounded-full transition-all shadow-md shadow-blue-500/20 disabled:opacity-50 flex items-center gap-2 cursor-pointer"
                >
                  {isSubmitting && <Loader2 className="w-4 h-4 animate-spin" />}
                  <span>Verificar Selección 3D</span>
                </button>
              </div>
            </form>
          ) : (
            <div className="space-y-3">
              <div
                className={`rounded-[20px] p-4 border space-y-2 ${
                  evaluation.is_structure_correct
                    ? 'bg-emerald-50/80 border-emerald-200'
                    : 'bg-amber-50/80 border-amber-200'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    {evaluation.is_structure_correct ? (
                      <CheckCircle2 className="w-5 h-5 text-emerald-600 shrink-0" />
                    ) : (
                      <AlertCircle className="w-5 h-5 text-amber-600 shrink-0" />
                    )}
                    <span className="text-sm font-semibold text-slate-900">
                      {evaluation.is_structure_correct
                        ? 'Estructura Correcta'
                        : `Estructura esperada: ${evaluation.expected_structure_name}`}
                    </span>
                  </div>
                  <div className="flex items-center gap-2 text-xs font-semibold">
                    <span className="text-slate-900">{evaluation.score.toFixed(1)}/10</span>
                    <span className="text-[#0b57d0] flex items-center gap-1">
                      <Award className="w-3.5 h-3.5" />+{evaluation.xp_awarded} XP
                    </span>
                  </div>
                </div>

                <p className="text-xs text-slate-700 leading-relaxed">
                  {evaluation.feedback}
                </p>
                <p className="text-xs text-slate-800 font-medium pt-1 border-t border-slate-200/70">
                  Perla clínica: {evaluation.clinical_pearl}
                </p>
              </div>

              <div className="flex justify-end">
                <button
                  type="button"
                  onClick={() => void loadNextQuestion(completedIds)}
                  className="py-2 px-5 bg-gradient-to-r from-cyan-600 via-blue-600 to-indigo-600 text-white text-xs font-medium rounded-full cursor-pointer shadow-sm"
                >
                  Siguiente Reto Anatómico
                </button>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
};

export default AnatomyQuizPanel;
