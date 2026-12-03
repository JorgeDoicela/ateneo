import React, { useEffect } from 'react';
import {
  RotateCcw,
  Maximize2,
  Minimize2,
} from 'lucide-react';
import { useAnatomyStore } from '../store/useAnatomyStore';
import { ORGAN_REGISTRY } from '../data/organRegistry';
import SyncEcgStrip from './SyncEcgStrip';
import SyncSpirometryStrip from './SyncSpirometryStrip';
import { auscultationEngine } from '../utils/auscultationAudioEngine';

export interface AnatomyControlDockProps {
  isFullscreen?: boolean;
  onToggleFullscreen?: () => void;
}

/**
 * Dock inferior unificado debajo del visor 3D (mantiene la escena superior completamente despejada).
 * Aloja el monitor fisiológico, herramientas espaciales, escenarios patológicos, sliders y capas.
 */
export const AnatomyControlDock: React.FC<AnatomyControlDockProps> = ({
  isFullscreen = false,
  onToggleFullscreen,
}) => {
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
  const interactionMode = useAnatomyStore((s) => s.interactionMode);
  const selectedStructureId = useAnatomyStore((s) => s.selectedStructureId);
  const pathologyMode = useAnatomyStore((s) => s.pathologyMode);
  const visibleLayers = useAnatomyStore((s) => s.visibleLayers);

  const togglePlaying = useAnatomyStore((s) => s.togglePlaying);
  const setCutawayActive = useAnatomyStore((s) => s.setCutawayActive);
  const toggleXrayMode = useAnatomyStore((s) => s.toggleXrayMode);
  const toggleExplode = useAnatomyStore((s) => s.toggleExplode);
  const toggleIsolateSelected = useAnatomyStore((s) => s.toggleIsolateSelected);
  const toggleExplodeLabels = useAnatomyStore((s) => s.toggleExplodeLabels);
  const toggleAuscultation = useAnatomyStore((s) => s.toggleAuscultation);
  const toggleInteractionMode = useAnatomyStore((s) => s.toggleInteractionMode);
  const triggerCameraReset = useAnatomyStore((s) => s.triggerCameraReset);
  const setActiveRate = useAnatomyStore((s) => s.setActiveRate);
  const setExplodeAmount = useAnatomyStore((s) => s.setExplodeAmount);
  const setPathologyMode = useAnatomyStore((s) => s.setPathologyMode);
  const toggleLayer = useAnatomyStore((s) => s.toggleLayer);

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
    <div className="bg-transparent px-2 sm:px-3 pt-1.5 pb-2 space-y-2.5">
      {/* Fila 1: Monitor fisiológico + Herramientas espaciales */}
      <div className="flex flex-wrap items-center justify-between gap-2.5">
        <div>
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

        <div className="flex flex-wrap items-center justify-end gap-1.5">
          <button
            type="button"
            onClick={toggleInteractionMode}
            title={
              interactionMode === 'pan'
                ? 'Modo Mover activo (arrastra para subir/bajar/desplazar). Clic para volver a Rotar'
                : 'Modo Rotar activo. Clic para cambiar a Mover/Desplazar la vista libremente'
            }
            className={`px-3 py-1.5 rounded-full backdrop-blur-md border text-xs font-medium shadow-xs cursor-pointer transition-colors ${
              interactionMode === 'pan'
                ? 'bg-gradient-to-r from-cyan-600 via-blue-600 to-indigo-600 text-white border-transparent'
                : 'bg-white/35 hover:bg-white/70 border-slate-300/40 text-slate-700 hover:text-[#0b57d0]'
            }`}
          >
            {interactionMode === 'pan' ? 'Mover' : 'Rotar'}
          </button>

          <button
            type="button"
            onClick={toggleExplode}
            title={
              isExploded
                ? `Ensamblar ${organ.shortName}`
                : 'Separar todas las secciones anatómicas (Despiece 3D)'
            }
            className={`px-3 py-1.5 rounded-full backdrop-blur-md border text-xs font-medium shadow-xs cursor-pointer transition-colors ${
              isExploded
                ? 'bg-gradient-to-r from-cyan-600 via-blue-600 to-indigo-600 text-white border-transparent'
                : 'bg-white/35 hover:bg-white/70 border-slate-300/40 text-slate-700 hover:text-[#0b57d0]'
            }`}
          >
            {isExploded ? 'Ensamblar' : 'Despiece'}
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
              className={`px-3 py-1.5 rounded-full backdrop-blur-md border text-xs font-medium shadow-xs cursor-pointer transition-colors ${
                auscultationActive
                  ? 'bg-gradient-to-r from-cyan-600 via-blue-600 to-indigo-600 text-white border-transparent'
                  : 'bg-white/35 hover:bg-white/70 border-slate-300/40 text-slate-700 hover:text-[#0b57d0]'
              }`}
            >
              Auscultar
            </button>
          )}

          {selectedStructureId && (
            <button
              type="button"
              onClick={toggleIsolateSelected}
              title="Aislar la estructura seleccionada en 360°"
              className={`px-3 py-1.5 rounded-full backdrop-blur-md border text-xs font-medium shadow-xs cursor-pointer transition-colors ${
                isolateSelected
                  ? 'bg-gradient-to-r from-cyan-600 via-blue-600 to-indigo-600 text-white border-transparent'
                  : 'bg-white/35 hover:bg-white/70 border-slate-300/40 text-slate-700 hover:text-[#0b57d0]'
              }`}
            >
              Aislar
            </button>
          )}

          {explodeAmount >= 0.25 && (
            <button
              type="button"
              onClick={toggleExplodeLabels}
              title="Mostrar u ocultar etiquetas 3D en las secciones separadas"
              className={`px-3 py-1.5 rounded-full backdrop-blur-md border text-xs font-medium shadow-xs cursor-pointer transition-colors ${
                showExplodeLabels
                  ? 'bg-gradient-to-r from-cyan-600 via-blue-600 to-indigo-600 text-white border-transparent'
                  : 'bg-white/35 hover:bg-white/70 border-slate-300/40 text-slate-700 hover:text-[#0b57d0]'
              }`}
            >
              Etiquetas
            </button>
          )}

          <button
            type="button"
            onClick={togglePlaying}
            title={isPlaying ? 'Pausar animación fisiológica' : 'Reanudar animación fisiológica'}
            className="px-3 py-1.5 rounded-full bg-white/35 hover:bg-white/70 backdrop-blur-md border border-slate-300/40 text-xs font-medium text-slate-700 hover:text-[#0b57d0] shadow-xs cursor-pointer transition-colors"
          >
            {isPlaying ? 'Pausar' : 'Activar'}
          </button>

          <button
            type="button"
            onClick={() => setCutawayActive(!cutawayActive)}
            title="Activar o desactivar plano de corte interno"
            className={`px-3 py-1.5 rounded-full backdrop-blur-md border text-xs font-medium shadow-xs cursor-pointer transition-colors ${
              cutawayActive
                ? 'bg-gradient-to-r from-cyan-600 via-blue-600 to-indigo-600 text-white border-transparent'
                : 'bg-white/35 hover:bg-white/70 border-slate-300/40 text-slate-700 hover:text-[#0b57d0]'
            }`}
          >
            Corte
          </button>

          <button
            type="button"
            onClick={toggleXrayMode}
            title="Transparencia de tejido para observar estructuras internas"
            className={`px-3 py-1.5 rounded-full backdrop-blur-md border text-xs font-medium shadow-xs cursor-pointer transition-colors ${
              xrayMode
                ? 'bg-gradient-to-r from-cyan-600 via-blue-600 to-indigo-600 text-white border-transparent'
                : 'bg-white/35 hover:bg-white/70 border-slate-300/40 text-slate-700 hover:text-[#0b57d0]'
            }`}
          >
            Rayos X
          </button>

          <button
            type="button"
            onClick={triggerCameraReset}
            title="Centrar y restablecer vista 3D"
            aria-label="Centrar y restablecer vista 3D"
            className="p-2 rounded-full bg-white/35 hover:bg-white/70 backdrop-blur-md border border-slate-300/40 text-slate-700 hover:text-[#0b57d0] shadow-xs cursor-pointer transition-colors"
          >
            <RotateCcw className="w-3.5 h-3.5" />
          </button>

          {onToggleFullscreen && (
            <button
              type="button"
              onClick={onToggleFullscreen}
              title={isFullscreen ? 'Salir de pantalla completa' : 'Ampliar visor a pantalla completa'}
              aria-label={isFullscreen ? 'Salir de pantalla completa' : 'Ampliar visor a pantalla completa'}
              className="p-2 rounded-full bg-white/35 hover:bg-white/70 backdrop-blur-md border border-slate-300/40 text-slate-700 hover:text-[#0b57d0] shadow-xs cursor-pointer transition-colors"
            >
              {isFullscreen ? (
                <Minimize2 className="w-3.5 h-3.5" />
              ) : (
                <Maximize2 className="w-3.5 h-3.5" />
              )}
            </button>
          )}
        </div>
      </div>

      {/* Fila 2: Escenarios patológicos + Sliders */}
      <div className="flex flex-wrap items-center justify-between gap-2.5">
        <div className="flex flex-wrap items-center gap-1.5">
          {organ.pathologies.map((preset) => {
            const isActive = pathologyMode === preset.id;
            return (
              <button
                key={preset.id}
                type="button"
                onClick={() => setPathologyMode(preset.id)}
                className={`px-2.5 py-1 rounded-full backdrop-blur-md border text-[11px] font-medium transition-all cursor-pointer ${
                  isActive
                    ? 'bg-gradient-to-r from-cyan-600 via-blue-600 to-indigo-600 text-white border-transparent shadow-xs'
                    : 'bg-white/35 hover:bg-white/70 border-slate-300/40 text-slate-700 hover:text-[#0b57d0]'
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

      {/* Fila 3: Capas anatómicas */}
      <div className="flex flex-wrap items-center gap-1.5">
        {organ.layerOrder.map((layer) => {
          const active = Boolean(visibleLayers[layer]);
          return (
            <button
              key={layer}
              type="button"
              onClick={() => toggleLayer(layer)}
              className={`px-2.5 py-1 rounded-full backdrop-blur-md text-[11px] font-medium border transition-colors cursor-pointer ${
                active
                  ? 'bg-blue-500/10 hover:bg-blue-500/15 border-blue-400/50 text-[#0b57d0]'
                  : 'bg-transparent hover:bg-white/50 border-slate-300/45 text-slate-500 hover:text-slate-700'
              }`}
            >
              {organ.layerLabels[layer] ?? layer}
            </button>
          );
        })}
      </div>
    </div>
  );
};

export default AnatomyControlDock;
