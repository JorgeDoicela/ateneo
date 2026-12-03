import React, { useEffect, useState } from 'react';
import { useAnatomyStore } from '../store/useAnatomyStore';
import { ORGAN_REGISTRY } from '../data/organRegistry';
import {
  evaluateAnatomyQuizAnswer,
  generateAnatomyQuizQuestion,
} from '../api/anatomyApi';
import type {
  AnatomyQuizDifficulty,
  AnatomyQuizEvaluation,
  AnatomyQuizMode,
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

const DIFFICULTY_OPTIONS: Array<{ label: string; value: AnatomyQuizDifficulty | null }> = [
  { label: 'Todas', value: null },
  { label: 'Básico', value: 'Básico' },
  { label: 'Intermedio', value: 'Intermedio' },
  { label: 'Avanzado', value: 'Avanzado' },
];

export const AnatomyQuizPanel: React.FC<AnatomyQuizPanelProps> = ({
  onQuizEvaluated,
}) => {
  const activeOrganId = useAnatomyStore((s) => s.activeOrganId);
  const selectedStructureId = useAnatomyStore((s) => s.selectedStructureId);
  const cutawayActive = useAnatomyStore((s) => s.cutawayActive);
  const explodeAmount = useAnatomyStore((s) => s.explodeAmount);
  const setSelectedStructure = useAnatomyStore((s) => s.setSelectedStructure);
  const setCutawayActive = useAnatomyStore((s) => s.setCutawayActive);
  const setExplodeAmount = useAnatomyStore((s) => s.setExplodeAmount);
  const applyDirectives = useAnatomyStore((s) => s.applyDirectives);
  const setActiveTab = useAnatomyStore((s) => s.setActiveTab);
  const setPendingTutorPrompt = useAnatomyStore((s) => s.setPendingTutorPrompt);

  const organ = ORGAN_REGISTRY[activeOrganId];

  const [quizMode, setQuizMode] = useState<AnatomyQuizMode>('curated');
  const [difficultyFilter, setDifficultyFilter] = useState<AnatomyQuizDifficulty | null>(null);
  const [question, setQuestion] = useState<AnatomyQuizQuestion | null>(null);
  const [completedIds, setCompletedIds] = useState<string[]>([]);
  const [explanation, setExplanation] = useState('');
  const [showHint, setShowHint] = useState(false);
  const [evaluation, setEvaluation] = useState<AnatomyQuizEvaluation | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadNextQuestion = async (
    exclude: string[],
    targetMode: AnatomyQuizMode = quizMode,
    targetDifficulty: AnatomyQuizDifficulty | null = difficultyFilter
  ) => {
    setIsLoading(true);
    setErrorMsg(null);
    setEvaluation(null);
    setExplanation('');
    setShowHint(false);
    setSelectedStructure(null);
    try {
      const q = await generateAnatomyQuizQuestion(activeOrganId, exclude, {
        mode: targetMode,
        difficulty: targetDifficulty,
      });
      setQuestion(q);
    } catch (err: unknown) {
      const detail =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ||
        (err instanceof Error ? err.message : null);
      setErrorMsg(detail || 'No se pudo cargar el reto clínico-anatómico.');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    setCompletedIds([]);
    void loadNextQuestion([], quizMode, difficultyFilter);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeOrganId]);

  const handleModeChange = (nextMode: AnatomyQuizMode) => {
    if (nextMode === quizMode || isLoading) return;
    setQuizMode(nextMode);
    setCompletedIds([]);
    void loadNextQuestion([], nextMode, difficultyFilter);
  };

  const handleDifficultyChange = (nextDiff: AnatomyQuizDifficulty | null) => {
    if (nextDiff === difficultyFilter || isLoading) return;
    setDifficultyFilter(nextDiff);
    setCompletedIds([]);
    void loadNextQuestion([], quizMode, nextDiff);
  };

  const handleActivateInternalView = () => {
    if (activeOrganId === 'heart') {
      setCutawayActive(true);
    } else {
      setExplodeAmount(0.65);
    }
  };

  const handleDebriefInTutor = () => {
    if (!question || !evaluation) return;
    const debriefPrompt = evaluation.is_structure_correct
      ? `Acabo de acertar el reto sobre ${evaluation.expected_structure_name}. Profundiza en su fisiopatología y puntos clave de evaluación clínica.`
      : `En la práctica 3D seleccioné ${evaluation.selected_structure_name} en lugar de ${evaluation.expected_structure_name}. Explícame la diferencia anatómica y clínica clave para no confundirlas.`;
    setPendingTutorPrompt(debriefPrompt);
    setActiveTab('tutor');
  };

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
      const detail =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ||
        (err instanceof Error ? err.message : null);
      setErrorMsg(detail || 'Error al evaluar tu selección anatómica.');
    } finally {
      setIsSubmitting(false);
    }
  };

  const selectedStruct = selectedStructureId
    ? organ.structureMap[selectedStructureId]
    : null;

  const needsInternalViewHelper =
    Boolean(question?.requires_internal_view) &&
    !evaluation &&
    !cutawayActive &&
    explodeAmount < 0.25;

  const justificationPlaceholder =
    activeOrganId === 'lungs'
      ? 'Explica la fisiopatología ventilatoria, signo radiológico (Rx) o hallazgo auscultatorio...'
      : 'Explica el mecanismo hemodinámico, territorio coronario o hallazgo semiológico/ECG...';

  return (
    <div className="space-y-3.5 overflow-y-auto pr-0.5 flex-1 min-h-0">
      {/* Controles planos de modalidad (Banco Validado vs. Generación IA) y Dificultad */}
      <div className="flex flex-wrap items-center justify-between gap-2 pb-2.5 border-b border-slate-200/60">
        <div className="flex items-center gap-4 text-xs" role="tablist" aria-label="Origen del reto">
          <button
            type="button"
            role="tab"
            aria-selected={quizMode === 'curated'}
            disabled={isLoading}
            onClick={() => handleModeChange('curated')}
            className={`pb-1 border-b-2 transition-colors cursor-pointer disabled:opacity-50 ${
              quizMode === 'curated'
                ? 'border-blue-600 text-[#0b57d0] font-semibold'
                : 'border-transparent text-slate-500 hover:text-slate-800 font-medium'
            }`}
          >
            Banco Validado
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={quizMode === 'ai_generated'}
            disabled={isLoading}
            onClick={() => handleModeChange('ai_generated')}
            className={`pb-1 border-b-2 transition-colors cursor-pointer disabled:opacity-50 ${
              quizMode === 'ai_generated'
                ? 'border-indigo-600 text-indigo-700 font-semibold'
                : 'border-transparent text-slate-500 hover:text-slate-800 font-medium'
            }`}
          >
            Generar con IA
          </button>
        </div>

        <div className="flex items-center gap-1.5 text-[11px]">
          {DIFFICULTY_OPTIONS.map((opt) => {
            const active = difficultyFilter === opt.value;
            return (
              <button
                key={opt.label}
                type="button"
                disabled={isLoading}
                onClick={() => handleDifficultyChange(opt.value)}
                className={`px-2 py-0.5 rounded-full transition-colors cursor-pointer disabled:opacity-50 ${
                  active
                    ? 'text-[#0b57d0] font-semibold underline underline-offset-4'
                    : 'text-slate-500 hover:text-slate-800'
                }`}
              >
                {opt.label}
              </button>
            );
          })}
        </div>
      </div>

      {errorMsg && (
        <div role="alert" className="p-3 rounded-2xl bg-red-50 border border-red-200 text-xs text-red-700">
          {errorMsg}
        </div>
      )}

      {isLoading ? (
        <div className="py-12 flex flex-col items-center justify-center text-slate-500 gap-2">
          <span className="text-xs">
            {quizMode === 'ai_generated'
              ? 'Generando reto clínico-anatómico inédito con IA y RAG...'
              : 'Preparando reto clínico-anatómico...'}
          </span>
        </div>
      ) : (
        question && (
          <>
            <div className="space-y-2">
              <div className="flex items-center justify-between gap-2 text-xs text-slate-500">
                <span className="font-semibold text-[#0b57d0] uppercase tracking-wide truncate">
                  {question.source_type === 'ai_generated' ? 'Reto IA 3D' : 'Reto Clínico 3D'} •{' '}
                  {organ.shortName} • {question.difficulty}
                  {question.source_type !== 'ai_generated' && question.bank_size
                    ? ` • ${Math.min(completedIds.length + (evaluation ? 0 : 1), question.bank_size)}/${question.bank_size}`
                    : ''}
                </span>
                <button
                  type="button"
                  onClick={() => void loadNextQuestion(completedIds)}
                  className="text-slate-600 hover:text-[#0b57d0] font-medium cursor-pointer shrink-0"
                >
                  {quizMode === 'ai_generated' ? 'Nuevo reto IA' : 'Otro reto'}
                </button>
              </div>

              <p className="text-sm text-slate-800 leading-relaxed border-l-2 border-[#0b57d0] pl-3.5 py-1">
                {question.clinical_vignette}
              </p>
              <p className="text-sm font-medium text-slate-900">{question.prompt}</p>
              <div className="flex flex-wrap items-center justify-between gap-1 text-[11px] text-slate-500">
                <span>
                  {question.evidence_source_type === 'gpc_ecuador' ? 'Evidencia GPC: ' : 'Referencia: '}
                  {question.gpc_reference}
                </span>
                {question.model_used && (
                  <span className="font-mono text-[10px] text-indigo-700">
                    {question.model_used}
                  </span>
                )}
              </div>
            </div>

            {needsInternalViewHelper && (
              <div className="flex items-center justify-between gap-2.5 px-3.5 py-2.5 rounded-[16px] bg-blue-50/70 border border-blue-200/70 text-xs text-slate-700">
                <span>
                  Esta estructura puede estar en el interior del modelo 3D.
                </span>
                <button
                  type="button"
                  onClick={handleActivateInternalView}
                  className="text-[#0b57d0] font-semibold hover:underline shrink-0 cursor-pointer"
                >
                  {activeOrganId === 'heart' ? 'Activar corte' : 'Activar despiece'}
                </button>
              </div>
            )}

            {!evaluation ? (
              <form onSubmit={handleEvaluate} className="space-y-3">
                <div className="p-3.5 rounded-[18px] border border-slate-200/80 bg-white flex items-center justify-between gap-2">
                  <div className="text-xs min-w-0">
                    <span className="text-slate-500 block">Estructura seleccionada en el 3D:</span>
                    <strong className="text-sm text-slate-900 block truncate">
                      {selectedStruct
                        ? `${selectedStruct.name} (${selectedStruct.latinName})`
                        : `Ninguna — haz clic sobre el modelo 3D o usa Estructuras`}
                    </strong>
                  </div>
                  <button
                    type="button"
                    onClick={() => setShowHint((v) => !v)}
                    className="text-xs text-[#0b57d0] hover:underline shrink-0 cursor-pointer"
                  >
                    Pista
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
                    Justificación fisiopatológica (evaluada por IA con rúbrica, hasta 4/10 pts)
                  </label>
                  <textarea
                    id="anatomy-quiz-justification"
                    rows={3}
                    value={explanation}
                    onChange={(e) => setExplanation(e.target.value)}
                    placeholder={justificationPlaceholder}
                    className="w-full rounded-[16px] border border-slate-300 focus:border-[#0b57d0] focus:ring-2 focus:ring-blue-500/20 px-3.5 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none resize-none"
                  />
                </div>

                <div className="flex justify-end">
                  <button
                    type="submit"
                    disabled={!selectedStructureId || isSubmitting}
                    className="py-2.5 px-6 bg-gradient-to-r from-cyan-600 via-blue-600 to-indigo-600 hover:from-cyan-700 hover:via-blue-700 hover:to-indigo-700 text-white font-medium text-sm rounded-full transition-all shadow-md shadow-blue-500/20 disabled:opacity-50 cursor-pointer"
                  >
                    {isSubmitting ? 'Evaluando...' : 'Verificar Selección 3D'}
                  </button>
                </div>
              </form>
            ) : (
              <div className="space-y-3">
                <div
                  className={`rounded-[20px] p-4 border space-y-2.5 ${
                    evaluation.is_structure_correct
                      ? 'bg-emerald-50/80 border-emerald-200'
                      : 'bg-amber-50/80 border-amber-200'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-semibold text-slate-900 truncate">
                      {evaluation.is_structure_correct
                        ? 'Estructura Correcta'
                        : `Estructura esperada: ${evaluation.expected_structure_name}`}
                    </span>
                    <div className="flex items-center gap-2 text-xs font-semibold shrink-0">
                      <span className="text-slate-900">{evaluation.score.toFixed(1)}/10</span>
                      <span className="text-[#0b57d0]">+{evaluation.xp_awarded} XP</span>
                    </div>
                  </div>

                  {/* Desglose analítico transparente (Precisión 3D vs. Rúbrica IA) */}
                  <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-slate-600 pb-1.5 border-b border-slate-200/70">
                    <span>
                      Precisión 3D:{' '}
                      <strong className="text-slate-900">
                        {(evaluation.spatial_score ?? (evaluation.is_structure_correct ? 6.0 : 0.0)).toFixed(1)}/6.0
                      </strong>
                    </span>
                    <span>•</span>
                    <span>
                      Razonamiento:{' '}
                      <strong className="text-slate-900">
                        {evaluation.reasoning_evaluated && evaluation.reasoning_score !== null && evaluation.reasoning_score !== undefined
                          ? `${evaluation.reasoning_score.toFixed(1)}/4.0`
                          : evaluation.evaluation_mode === 'spatial_only_llm_unavailable'
                            ? 'IA no disponible'
                            : 'No enviado'}
                      </strong>
                    </span>
                    {evaluation.model_used && (
                      <>
                        <span>•</span>
                        <span className="font-mono text-[10px] text-indigo-700">
                          {evaluation.model_used}
                        </span>
                      </>
                    )}
                  </div>

                  <p className="text-xs text-slate-700 leading-relaxed">
                    {evaluation.feedback}
                  </p>

                  {evaluation.strengths && evaluation.strengths.length > 0 && (
                    <div className="text-xs space-y-0.5">
                      <span className="font-semibold text-emerald-700">Aciertos clínicos:</span>
                      <ul className="list-disc pl-4 text-slate-700 space-y-0.5">
                        {evaluation.strengths.map((item) => (
                          <li key={item}>{item}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {evaluation.omissions && evaluation.omissions.length > 0 && (
                    <div className="text-xs space-y-0.5">
                      <span className="font-semibold text-amber-700">Omisiones formativas:</span>
                      <ul className="list-disc pl-4 text-slate-700 space-y-0.5">
                        {evaluation.omissions.map((item) => (
                          <li key={item}>{item}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                  <p className="text-xs text-slate-800 font-medium pt-1.5 border-t border-slate-200/70">
                    Perla clínica: {evaluation.clinical_pearl}
                  </p>

                  {evaluation.gpc_citation && (
                    <div className="pt-1.5 border-t border-slate-200/70 space-y-1 text-[11px] text-indigo-800">
                      <div className="font-medium">{evaluation.gpc_citation}</div>
                      {evaluation.gpc_excerpt && (
                        <p className="text-[11px] text-slate-600 leading-relaxed">
                          “{evaluation.gpc_excerpt}...”
                        </p>
                      )}
                    </div>
                  )}
                </div>

                <div className="flex flex-wrap items-center justify-between gap-2">
                  <button
                    type="button"
                    onClick={handleDebriefInTutor}
                    className="py-2 px-4 rounded-full border border-slate-200/80 bg-white hover:border-[#0b57d0] text-slate-700 hover:text-[#0b57d0] text-xs font-medium transition-colors cursor-pointer"
                  >
                    Analizar en el Tutor IA
                  </button>

                  <button
                    type="button"
                    onClick={() => void loadNextQuestion(completedIds)}
                    className="py-2 px-5 bg-gradient-to-r from-cyan-600 via-blue-600 to-indigo-600 text-white text-xs font-medium rounded-full cursor-pointer shadow-sm"
                  >
                    {quizMode === 'ai_generated'
                      ? 'Generar Siguiente Reto IA'
                      : 'Siguiente Reto Anatómico'}
                  </button>
                </div>
              </div>
            )}
          </>
        )
      )}
    </div>
  );
};

export default AnatomyQuizPanel;
