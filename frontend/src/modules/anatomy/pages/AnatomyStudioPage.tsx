import React, { Suspense, useEffect, useRef, useState } from 'react';
import { useNavigate, useParams, useSearchParams } from 'react-router-dom';
import {
  ArrowLeft,
  HeartPulse,
  Wind,
  MessageSquare,
  Target,
  Loader2,
} from 'lucide-react';
import { useAnatomyStore } from '../store/useAnatomyStore';
import { ORGAN_LIST, ORGAN_REGISTRY } from '../data/organRegistry';
import type { OrganId } from '../types/anatomy';
import Organ3DCanvas from '../components/Organ3DCanvas';
import {
  AnatomyCanvasOverlay,
  AnatomyControlDock,
} from '../components/AnatomyToolbar';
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
  const [isFullscreen, setIsFullscreen] = useState(false);

  const activeOrganId = useAnatomyStore((s) => s.activeOrganId);
  const setActiveOrgan = useAnatomyStore((s) => s.setActiveOrgan);
  const activeTab = useAnatomyStore((s) => s.activeTab);
  const setActiveTab = useAnatomyStore((s) => s.setActiveTab);
  const pathologyMode = useAnatomyStore((s) => s.pathologyMode);
  const resetStudio = useAnatomyStore((s) => s.resetStudio);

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
      navigate('/hospital-3d');
    } else {
      navigate('/cases');
    }
  };

  const handleSelectOrgan = (targetId: OrganId) => {
    if (targetId === activeOrganId) return;
    setActiveOrgan(targetId);
    const suffix = fromHospital ? '?from=hospital-3d' : '';
    navigate(`/anatomy/${targetId}${suffix}`, { replace: true });
  };

  return (
    <div className="w-full max-w-[1680px] mx-auto px-4 sm:px-8 lg:px-12 py-5 sm:py-6">
      {/* Cabecera institucional con retorno a la izquierda y selector multi-órgano */}
      <div className="mb-5 flex flex-col gap-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <button
            type="button"
            onClick={handleBack}
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#0b57d0] hover:text-blue-700 transition-colors cursor-pointer"
          >
            <ArrowLeft className="w-4 h-4" />
            <span>
              {fromHospital ? 'Volver al Hospital 3D' : 'Volver al Catálogo de Casos'}
            </span>
          </button>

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
                  className={`pb-2 text-xs sm:text-sm flex items-center gap-1.5 border-b-2 -mb-[1px] transition-colors cursor-pointer ${
                    isSelected
                      ? 'border-cyan-600 text-[#0b57d0] font-semibold'
                      : 'border-transparent text-slate-500 hover:text-slate-800 font-medium'
                  }`}
                >
                  {item.id === 'lungs' ? (
                    <Wind className="w-4 h-4" />
                  ) : (
                    <HeartPulse className="w-4 h-4" />
                  )}
                  <span>{item.name}</span>
                </button>
              );
            })}
          </div>
        </div>

        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <div className="flex items-center gap-2.5">
            {activeOrganId === 'lungs' ? (
              <Wind className="w-6 h-6 text-[#0b57d0] shrink-0" />
            ) : (
              <HeartPulse className="w-6 h-6 text-[#0b57d0] shrink-0" />
            )}
            <div>
              <h1 className="text-2xl sm:text-[30px] font-normal text-[#1f1f1f] tracking-normal font-heading leading-tight">
                Estudio Anatómico 3D — {organ.name}
              </h1>
              <p className="text-xs text-slate-500 mt-0.5">{organ.subtitle}</p>
            </div>
          </div>

          {activePreset && pathologyMode !== 'normal' && (
            <span className="text-xs font-semibold text-amber-700">
              Escenario activo: {activePreset.label}
            </span>
          )}
        </div>
      </div>

      {/* Layout Split-Screen 50/50 Canónico de Ateneo+ */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-stretch">
        {/* Columna Izquierda (50% / 6 cols): Visor PBR sin obstrucciones + Dock inferior desacoplado */}
        <section
          ref={viewerSectionRef}
          aria-label={`Visor 3D de ${organ.name}`}
          className={`lg:col-span-6 bg-white shadow-xs border border-slate-200/50 overflow-hidden flex flex-col ${
            isFullscreen ? 'rounded-none h-screen w-screen' : 'rounded-[28px] min-h-[560px] lg:min-h-[680px]'
          }`}
        >
          <div className="relative flex-1 min-h-[420px] sm:min-h-[490px] w-full">
            <Suspense
              fallback={
                <div className="w-full h-full flex flex-col items-center justify-center gap-2 text-slate-500">
                  <Loader2 className="w-7 h-7 text-[#0b57d0] animate-spin" />
                  <span className="text-xs">Cargando modelo anatómico 3D...</span>
                </div>
              }
            >
              <Organ3DCanvas organId={activeOrganId} />
            </Suspense>

            <AnatomyCanvasOverlay
              isFullscreen={isFullscreen}
              onToggleFullscreen={handleToggleFullscreen}
            />
          </div>

          <AnatomyControlDock />
        </section>

        {/* Columna Derecha (50% / 6 cols): Ficha Anatómica + Pestañas Planas (Tutor IA / Práctica 3D) */}
        <section
          aria-label="Tutor IA y Evaluación Anatómica"
          className="lg:col-span-6 bg-white rounded-[28px] shadow-xs border border-slate-200/50 p-5 sm:p-6 flex flex-col"
        >
          <StructureInspectorCard />

          {/* Pestañas planas canónicas de Ateneo+ */}
          <div className="flex items-center gap-6 border-b border-slate-200 mb-4">
            <button
              type="button"
              onClick={() => setActiveTab('tutor')}
              className={`pb-2.5 text-sm flex items-center gap-1.5 border-b-2 -mb-[2px] transition-colors cursor-pointer ${
                activeTab === 'tutor'
                  ? 'border-cyan-600 text-cyan-700 font-semibold'
                  : 'border-transparent text-slate-500 hover:text-slate-800 font-medium'
              }`}
            >
              <MessageSquare className="w-4 h-4" />
              <span>Tutor IA Anatómico</span>
            </button>

            <button
              type="button"
              onClick={() => setActiveTab('quiz')}
              className={`pb-2.5 text-sm flex items-center gap-1.5 border-b-2 -mb-[2px] transition-colors cursor-pointer ${
                activeTab === 'quiz'
                  ? 'border-blue-600 text-blue-700 font-semibold'
                  : 'border-transparent text-slate-500 hover:text-slate-800 font-medium'
              }`}
            >
              <Target className="w-4 h-4" />
              <span>Práctica en el 3D</span>
            </button>
          </div>

          <div className="flex-1">
            {activeTab === 'tutor' ? (
              <AnatomyAITutorPanel
                onQuestionSent={(question) =>
                  recordEvent('tutor_question', { metadata: { length: question.length } })
                }
              />
            ) : (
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
            )}
          </div>
        </section>
      </div>
    </div>
  );
};

export default AnatomyStudioPage;
