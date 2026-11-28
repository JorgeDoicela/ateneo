import React, { useEffect } from 'react';
import {
  Play,
  Pause,
  Scissors,
  Eye,
  RotateCcw,
  Layers,
  Activity,
  Expand,
  Focus,
  Tag,
  Volume2,
  VolumeX,
} from 'lucide-react';
import { useAnatomyStore } from '../store/useAnatomyStore';
import { ORGAN_REGISTRY } from '../data/organRegistry';
import SyncEcgStrip from './SyncEcgStrip';
import SyncSpirometryStrip from './SyncSpirometryStrip';
import { auscultationEngine } from '../utils/auscultationAudioEngine';

export const AnatomyToolbar: React.FC = () => {
  const activeOrganId = useAnatomyStore((s) => s.activeOrganId);
  const bpm = useAnatomyStore((s) => s.bpm);
  const respiratoryRate = useAnatomyStore((s) => s.respiratoryRate);
  const isPlaying = useAnatomyStore((s) => s.isPlaying);
  const cutawayActive = useAnatomyStore((s) => s.cutawayActive);
  const xrayMode = useAnatomyStore((s) => s.xrayMode);
  const explodeAmount = useAnatomyStore((s) => s.explodeAmount);
  const isolateSelected = useAnatomyStore((s) => s.isolateSelected);
  const showExplodeLabels = useAnatomyStore((s) => s.showExplodeLabels);
  const auscultationActive = useAnatomyStore((s) => s.auscultationActive);
  const selectedStructureId = useAnatomyStore((s) => s.selectedStructureId);
  const pathologyMode = useAnatomyStore((s) => s.pathologyMode);
  const visibleLayers = useAnatomyStore((s) => s.visibleLayers);

  const setActiveRate = useAnatomyStore((s) => s.setActiveRate);
  const togglePlaying = useAnatomyStore((s) => s.togglePlaying);
  const setCutawayActive = useAnatomyStore((s) => s.setCutawayActive);
  const toggleXrayMode = useAnatomyStore((s) => s.toggleXrayMode);
  const setExplodeAmount = useAnatomyStore((s) => s.setExplodeAmount);
  const toggleExplode = useAnatomyStore((s) => s.toggleExplode);
  const toggleIsolateSelected = useAnatomyStore((s) => s.toggleIsolateSelected);
  const toggleExplodeLabels = useAnatomyStore((s) => s.toggleExplodeLabels);
  const toggleAuscultation = useAnatomyStore((s) => s.toggleAuscultation);
  const setPathologyMode = useAnatomyStore((s) => s.setPathologyMode);
  const toggleLayer = useAnatomyStore((s) => s.toggleLayer);
  const triggerCameraReset = useAnatomyStore((s) => s.triggerCameraReset);

  const organ = ORGAN_REGISTRY[activeOrganId];
  const activePreset = organ.pathologies.find((p) => p.id === pathologyMode);
  const isExploded = explodeAmount > 0.15;
  const activeRate = activeOrganId === 'lungs' ? respiratoryRate : bpm;

  // Sincronizar motor de auscultación Web Audio en Sistema Respiratorio
  useEffect(() => {
    if (activeOrganId === 'lungs' && auscultationActive && isPlaying) {
      const soundType = activePreset?.auscultationSound ?? 'vesicular';
      auscultationEngine.start(soundType, respiratoryRate);
      auscultationEngine.update(soundType, respiratoryRate);
    } else {
      auscultationEngine.stop();
    }
    return () => {
      auscultationEngine.stop();
    };
  }, [activeOrganId, auscultationActive, isPlaying, activePreset, respiratoryRate]);

  return (
    <>
      {/* Monitor fisiológico sincronizado (ECG en Corazón / Curva Ventilatoria en Pulmones) */}
      <div className="absolute top-3 left-3 z-10 pointer-events-auto">
        {organ.monitorType === 'spirometry' ? (
          <SyncSpirometryStrip
            respiratoryRate={respiratoryRate}
            isPlaying={isPlaying}
            pattern={activePreset?.ventilatoryPattern ?? 'normal'}
            spo2={activePreset?.spo2 ?? 98}
          />
        ) : (
          <SyncEcgStrip
            bpm={bpm}
            isPlaying={isPlaying}
            stElevation={Boolean(activePreset?.stElevation)}
          />
        )}
      </div>

      {/* Botonera superior derecha */}
      <div className="absolute top-3 right-3 z-10 flex flex-wrap items-center justify-end gap-1.5 max-w-[58%] pointer-events-auto">
        <button
          type="button"
          onClick={toggleExplode}
          title={
            isExploded
              ? `Ensamblar ${organ.shortName}`
              : 'Separar todas las secciones anatómicas (Despiece 3D)'
          }
          className={`px-3 py-1.5 rounded-full backdrop-blur-md border text-xs font-medium flex items-center gap-1.5 shadow-xs cursor-pointer transition-colors ${
            isExploded
              ? 'bg-gradient-to-r from-cyan-600 via-blue-600 to-indigo-600 text-white border-transparent'
              : 'bg-white/90 hover:bg-white border-slate-200/80 text-slate-700 hover:text-[#0b57d0]'
          }`}
        >
          <Expand className="w-3.5 h-3.5" />
          <span>{isExploded ? 'Ensamblar' : 'Despiece'}</span>
        </button>

        {activeOrganId === 'lungs' && (
          <button
            type="button"
            onClick={toggleAuscultation}
            title={
              auscultationActive
                ? 'Silenciar auscultación pulmonar'
                : 'Activar auscultación pulmonar clínica (Web Audio)'
            }
            className={`px-3 py-1.5 rounded-full backdrop-blur-md border text-xs font-medium flex items-center gap-1.5 shadow-xs cursor-pointer transition-colors ${
              auscultationActive
                ? 'bg-gradient-to-r from-cyan-600 via-blue-600 to-indigo-600 text-white border-transparent'
                : 'bg-white/90 hover:bg-white border-slate-200/80 text-slate-700 hover:text-[#0b57d0]'
            }`}
          >
            {auscultationActive ? (
              <Volume2 className="w-3.5 h-3.5" />
            ) : (
              <VolumeX className="w-3.5 h-3.5 text-[#0b57d0]" />
            )}
            <span className="hidden sm:inline">Auscultar</span>
          </button>
        )}

        {selectedStructureId && (
          <button
            type="button"
            onClick={toggleIsolateSelected}
            title="Aislar la estructura seleccionada en 360°"
            className={`px-3 py-1.5 rounded-full backdrop-blur-md border text-xs font-medium flex items-center gap-1.5 shadow-xs cursor-pointer transition-colors ${
              isolateSelected
                ? 'bg-gradient-to-r from-cyan-600 via-blue-600 to-indigo-600 text-white border-transparent'
                : 'bg-white/90 hover:bg-white border-slate-200/80 text-slate-700 hover:text-[#0b57d0]'
            }`}
          >
            <Focus className="w-3.5 h-3.5" />
            <span>Aislar</span>
          </button>
        )}

        {explodeAmount >= 0.25 && (
          <button
            type="button"
            onClick={toggleExplodeLabels}
            title="Mostrar u ocultar etiquetas 3D en las secciones separadas"
            className={`px-3 py-1.5 rounded-full backdrop-blur-md border text-xs font-medium flex items-center gap-1.5 shadow-xs cursor-pointer transition-colors ${
              showExplodeLabels
                ? 'bg-gradient-to-r from-cyan-600 via-blue-600 to-indigo-600 text-white border-transparent'
                : 'bg-white/90 hover:bg-white border-slate-200/80 text-slate-700 hover:text-[#0b57d0]'
            }`}
          >
            <Tag className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">Etiquetas</span>
          </button>
        )}

        <button
          type="button"
          onClick={togglePlaying}
          title={isPlaying ? 'Pausar animación fisiológica' : 'Reanudar animación fisiológica'}
          className="px-3 py-1.5 rounded-full bg-white/90 hover:bg-white backdrop-blur-md border border-slate-200/80 text-xs font-medium text-slate-700 hover:text-[#0b57d0] flex items-center gap-1.5 shadow-xs cursor-pointer transition-colors"
        >
          {isPlaying ? (
            <Pause className="w-3.5 h-3.5 text-[#0b57d0]" />
          ) : (
            <Play className="w-3.5 h-3.5 text-[#0b57d0]" />
          )}
          <span className="hidden sm:inline">{isPlaying ? 'Pausar' : 'Activar'}</span>
        </button>

        <button
          type="button"
          onClick={() => setCutawayActive(!cutawayActive)}
          title="Activar o desactivar plano de corte interno"
          className={`px-3 py-1.5 rounded-full backdrop-blur-md border text-xs font-medium flex items-center gap-1.5 shadow-xs cursor-pointer transition-colors ${
            cutawayActive
              ? 'bg-gradient-to-r from-cyan-600 via-blue-600 to-indigo-600 text-white border-transparent'
              : 'bg-white/90 hover:bg-white border-slate-200/80 text-slate-700 hover:text-[#0b57d0]'
          }`}
        >
          <Scissors className="w-3.5 h-3.5" />
          <span className="hidden sm:inline">Corte</span>
        </button>

        <button
          type="button"
          onClick={toggleXrayMode}
          title="Transparencia de tejido para observar estructuras internas"
          className={`px-3 py-1.5 rounded-full backdrop-blur-md border text-xs font-medium flex items-center gap-1.5 shadow-xs cursor-pointer transition-colors ${
            xrayMode
              ? 'bg-gradient-to-r from-cyan-600 via-blue-600 to-indigo-600 text-white border-transparent'
              : 'bg-white/90 hover:bg-white border-slate-200/80 text-slate-700 hover:text-[#0b57d0]'
          }`}
        >
          <Eye className="w-3.5 h-3.5" />
          <span className="hidden sm:inline">Rayos X</span>
        </button>

        <button
          type="button"
          onClick={triggerCameraReset}
          title="Restablecer ángulo de cámara"
          className="p-2 rounded-full bg-white/90 hover:bg-white backdrop-blur-md border border-slate-200/80 text-slate-700 hover:text-[#0b57d0] shadow-xs cursor-pointer transition-colors"
        >
          <RotateCcw className="w-3.5 h-3.5" />
        </button>
      </div>

      {/* Barra inferior de cristal líquido: Patologías, Despiece, Frecuencia y Capas */}
      <div className="absolute bottom-3 inset-x-3 z-10 pointer-events-auto">
        <div className="bg-white/90 backdrop-blur-xl rounded-[22px] border border-white/90 shadow-md p-3 space-y-2.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-1.5">
              <Activity className="w-3.5 h-3.5 text-[#0b57d0] shrink-0" />
              {organ.pathologies.map((preset) => {
                const isActive = pathologyMode === preset.id;
                return (
                  <button
                    key={preset.id}
                    type="button"
                    onClick={() => setPathologyMode(preset.id)}
                    className={`px-2.5 py-1 rounded-full text-[11px] font-medium transition-all cursor-pointer ${
                      isActive
                        ? 'bg-gradient-to-r from-cyan-600 via-blue-600 to-indigo-600 text-white shadow-xs'
                        : 'bg-slate-100/90 hover:bg-slate-200/80 text-slate-700'
                    }`}
                  >
                    {preset.shortLabel}
                  </button>
                );
              })}
            </div>

            <div className="flex flex-wrap items-center gap-3 text-xs text-slate-600">
              <div className="flex items-center gap-2">
                <label htmlFor="anatomy-explode-slider" className="font-medium whitespace-nowrap">
                  Despiece:{' '}
                  <strong className="font-mono text-slate-900">
                    {Math.round(explodeAmount * 100)}%
                  </strong>
                </label>
                <input
                  id="anatomy-explode-slider"
                  type="range"
                  min={0}
                  max={100}
                  step={5}
                  value={Math.round(explodeAmount * 100)}
                  onChange={(e) => setExplodeAmount(Number(e.target.value) / 100)}
                  className="w-24 accent-cyan-600 cursor-pointer"
                />
              </div>

              <div className="flex items-center gap-2">
                <label htmlFor="anatomy-rate-slider" className="font-medium whitespace-nowrap">
                  {organ.rateLabel}:{' '}
                  <strong className="font-mono text-slate-900">{activeRate}</strong>{' '}
                  {organ.rateUnit}
                </label>
                <input
                  id="anatomy-rate-slider"
                  type="range"
                  min={organ.rateMin}
                  max={organ.rateMax}
                  step={1}
                  value={activeRate}
                  onChange={(e) => setActiveRate(Number(e.target.value))}
                  className="w-20 accent-blue-600 cursor-pointer"
                />
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-1.5 pt-1 border-t border-slate-200/70">
            <Layers className="w-3.5 h-3.5 text-slate-500 shrink-0 mr-0.5" />
            {organ.layerOrder.map((layer) => {
              const active = Boolean(visibleLayers[layer]);
              return (
                <button
                  key={layer}
                  type="button"
                  onClick={() => toggleLayer(layer)}
                  className={`px-2.5 py-1 rounded-full text-[11px] font-medium border transition-colors cursor-pointer ${
                    active
                      ? 'bg-blue-50/80 border-blue-300/80 text-[#0b57d0]'
                      : 'bg-white/70 border-slate-200 text-slate-500 hover:text-slate-700'
                  }`}
                >
                  {organ.layerLabels[layer] ?? layer}
                </button>
              );
            })}
          </div>
        </div>
      </div>
    </>
  );
};

export default AnatomyToolbar;
