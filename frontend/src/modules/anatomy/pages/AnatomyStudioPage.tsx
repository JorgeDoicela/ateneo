import React, { Suspense, useEffect, useRef, useState } from 'react';
import { useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';
import { useAnatomyStore } from '../store/useAnatomyStore';
import { ORGAN_LIST, ORGAN_REGISTRY } from '../data/organRegistry';
import type { OrganId } from '../types/anatomy';
import Organ3DCanvas from '../components/Organ3DCanvas';
import { AnatomyControlDock } from '../components/AnatomyToolbar';
import StructureInspectorCard from '../components/StructureInspectorCard';
import AnatomyAITutorPanel from '../components/AnatomyAITutorPanel';
import AnatomyQuizPanel from '../components/AnatomyQuizPanel';
import { useAnatomyTelemetry } from '../hooks/useAnatomyTelemetry';

function resolveOrganId(param?: string): OrganId {
  if (param === 'lungs') return 'lungs';
  return 'heart';
}

export const AnatomyStudioPage: React.FC = () => {
  const navigate = useNavigate();
  const { organId: organParam } = useParams<{ organId?: string }>();
  const [searchParams] = useSearchParams();
  const fromHospital = searchParams.get('from') === 'hospital-3d';

  const resolvedOrganId = resolveOrganId(organParam);
  const viewerSectionRef = useRef<HTMLElement | null>(null);
  const returnTimerRef = useRef<number | null>(null);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [isReturningToHospital, setIsReturningToHospital] = useState(false);
  const [hasOpenedQuiz, setHasOpenedQuiz] = useState(false);

  const activeOrganId = useAnatomyStore((s) => s.activeOrganId);
  const setActiveOrgan = useAnatomyStore((s) => s.setActiveOrgan);
  const activeTab = useAnatomyStore((s) => s.activeTab);
  const setActiveTab = useAnatomyStore((s) => s.setActiveTab);
  const pathologyMode = useAnatomyStore((s) => s.pathologyMode);
  const resetStudio = useAnatomyStore((s) => s.resetStudio);

  useEffect(() => {
    if (activeTab === 'quiz') {
      setHasOpenedQuiz(true);
    }
  }, [activeTab]);

  const { recordEvent } = useAnatomyTelemetry();

  useEffect(() => {
    const onFsChange = () => setIsFullscreen(Boolean(document.fullscreenElement));
    document.addEventListener('fullscreenchange', onFsChange);
    return () => document.removeEventListener('fullscreenchange', onFsChange);
  }, []);

  const handleToggleFullscreen = async () => {
    if (!viewerSectionRef.current) return;
    try {
      if (!document.fullscreenElement) {
        await viewerSectionRef.current.requestFullscreen();
      } else {
        await document.exitFullscreen();
      }
    } catch {
      // Silencioso si el navegador restringe fullscreen
    }
  };

  useEffect(() => {
    if (activeOrganId !== resolvedOrganId) {
      setActiveOrgan(resolvedOrganId);
    }
  }, [resolvedOrganId, activeOrganId, setActiveOrgan]);

  useEffect(() => {
    return () => {
      resetStudio('heart');
    };
  }, [resetStudio]);

  const organ = ORGAN_REGISTRY[activeOrganId];
  const activePreset = organ.pathologies.find((p) => p.id === pathologyMode);

  const handleBack = () => {
    if (fromHospital) {
      if (isReturningToHospital) return;
      setIsReturningToHospital(true);
      returnTimerRef.current = window.setTimeout(() => {
        navigate('/hospital-3d', { state: { fromAnatomy: true } });
      }, 240);
    } else {
      navigate('/cases');
    }
  };

  useEffect(() => {
    return () => {
      if (returnTimerRef.current !== null) {
        window.clearTimeout(returnTimerRef.current);
      }
    };
  }, []);

  const handleSelectOrgan = (targetId: OrganId) => {
    if (targetId === activeOrganId) return;
    setActiveOrgan(targetId);
    const suffix = fromHospital ? '?from=hospital-3d' : '';
    navigate(`/anatomy/${targetId}${suffix}`, { replace: true });
  };

  return (
    <div
      className={`w-full max-w-[1680px] mx-auto px-4 sm:px-8 lg:px-10 py-4 sm:py-5 lg:h-screen lg:flex lg:flex-col ${
        isReturningToHospital ? 'animate-anatomy-exit' : 'animate-anatomy-enter'
      }`}
    >
      {/* Cabecera dedicada inmersiva con retorno y selector multi-órgano */}
      <div className="mb-3 sm:mb-4 flex flex-col gap-2 shrink-0">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={handleBack}
              aria-label={fromHospital ? 'Volver al Hospital 3D' : 'Volver al Catálogo de Casos'}
              title={fromHospital ? 'Volver al Hospital 3D' : 'Volver al Catálogo de Casos'}
              className="p-1.5 -ml-1.5 text-slate-600 hover:text-[#0b57d0] transition-colors cursor-pointer shrink-0"
            >
              <ArrowLeft className="w-6 h-6" />
            </button>
            <h1 className="text-2xl sm:text-[30px] font-normal text-[#1f1f1f] tracking-normal font-heading leading-tight">
              Estudio Anatómico 3D — {organ.name}
            </h1>
          </div>

          {/* Selector plano de sistemas anatómicos (estándar pestañas planas Ateneo+) */}
          <div
            role="tablist"
            aria-label="Sistemas anatómicos disponibles"
            className="flex items-center gap-5 border-b border-slate-200"
          >
            {ORGAN_LIST.map((item) => {
              const isSelected = item.id === activeOrganId;
              return (
                <button
                  key={item.id}
                  role="tab"
                  aria-selected={isSelected}
                  type="button"
                  onClick={() => handleSelectOrgan(item.id)}
                  className={`pb-2 text-xs sm:text-sm border-b-2 -mb-[1px] transition-colors cursor-pointer ${
                    isSelected
                      ? 'border-cyan-600 text-[#0b57d0] font-semibold'
                      : 'border-transparent text-slate-500 hover:text-slate-800 font-medium'
                  }`}
                >
                  {item.name}
                </button>
              );
            })}
          </div>
        </div>

        {activePreset && pathologyMode !== 'normal' && (
          <div className="flex justify-end">
            <span className="text-xs font-semibold text-amber-700">
              Escenario activo: {activePreset.label}
            </span>
          </div>
        )}
      </div>

      {/* Layout Split-Screen Adaptativo */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 lg:gap-6 items-stretch lg:flex-1 lg:min-h-0">
        {/* Columna Izquierda: Visor PBR sin obstrucciones + Dock inferior integrado */}
        <section
          ref={viewerSectionRef}
          aria-label={`Visor 3D de ${organ.name}`}
          className={`relative lg:col-span-7 xl:col-span-8 overflow-hidden flex flex-col ${
            isFullscreen
              ? 'bg-[#f0f4f9] rounded-none h-screen w-screen'
              : 'bg-transparent rounded-[28px] min-h-[540px] lg:min-h-0 lg:h-full'
          }`}
        >
          <div className="relative h-[340px] sm:h-[390px] lg:absolute lg:inset-0 w-full lg:h-full">
            <Suspense
              fallback={
                <div className="w-full h-full flex items-center justify-center text-slate-500">
                  <span className="text-xs">Cargando modelo anatómico 3D...</span>
                </div>
              }
            >
              <Organ3DCanvas organId={activeOrganId} />
            </Suspense>
          </div>

          <div className="relative z-10 lg:mt-auto pointer-events-auto">
            <AnatomyControlDock
              isFullscreen={isFullscreen}
              onToggleFullscreen={handleToggleFullscreen}
            />
          </div>
        </section>

        {/* Columna Derecha: Ficha Anatómica + Pestañas Planas (Tutor IA / Práctica 3D) */}
        <section
          aria-label="Tutor IA y Evaluación Anatómica"
          className="lg:col-span-5 xl:col-span-4 bg-white/45 backdrop-blur-2xl rounded-[28px] shadow-sm shadow-indigo-500/5 border border-white/70 p-5 sm:p-6 flex flex-col lg:h-full lg:min-h-0"
        >
            <StructureInspectorCard />

            {/* Pestañas planas canónicas de Ateneo+ */}
            <div className="flex items-center gap-6 border-b border-slate-200/60 mb-4">
            <button
              type="button"
              onClick={() => setActiveTab('tutor')}
              className={`pb-2.5 text-sm border-b-2 -mb-[2px] transition-colors cursor-pointer ${
                activeTab === 'tutor'
                  ? 'border-cyan-600 text-cyan-700 font-semibold'
                  : 'border-transparent text-slate-500 hover:text-slate-800 font-medium'
              }`}
            >
              Tutor IA Anatómico
            </button>

            <button
              type="button"
              onClick={() => setActiveTab('quiz')}
              className={`pb-2.5 text-sm border-b-2 -mb-[2px] transition-colors cursor-pointer ${
                activeTab === 'quiz'
                  ? 'border-blue-600 text-blue-700 font-semibold'
                  : 'border-transparent text-slate-500 hover:text-slate-800 font-medium'
              }`}
            >
              Práctica en el 3D
            </button>
          </div>

          {/* Preservación de estado entre pestañas: Tutor y Práctica no se destruyen al alternar */}
          <div className="flex-1 min-h-0 flex flex-col">
            <div className={activeTab === 'tutor' ? 'flex-1 min-h-0 flex flex-col' : 'hidden'}>
              <AnatomyAITutorPanel
                onTurnCompleted={(telemetry) =>
                  recordEvent('tutor_question', {
                    metadata: {
                      length: telemetry.questionLength,
                      inference_mode: telemetry.inferenceMode ?? null,
                      model_used: telemetry.modelUsed ?? null,
                      directives_count: telemetry.directivesCount,
                      gpc_cited: telemetry.gpcCited,
                      socratic_mode: telemetry.socraticMode,
                      latency_ms: telemetry.latencyMs,
                    },
                  })
                }
              />
            </div>

            {hasOpenedQuiz && (
              <div className={activeTab === 'quiz' ? 'flex-1 min-h-0 flex flex-col' : 'hidden'}>
                <AnatomyQuizPanel
                  onQuizEvaluated={(res) =>
                    recordEvent('quiz_attempt', {
                      structure_id: res.selectedStructureId,
                      is_correct: res.isCorrect,
                      score: res.score,
                      metadata: { question_id: res.questionId },
                    })
                  }
                />
              </div>
            )}
          </div>
        </section>
      </div>
    </div>
  );
};

export default AnatomyStudioPage;
