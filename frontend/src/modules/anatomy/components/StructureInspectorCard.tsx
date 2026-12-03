import React from 'react';
import { ChevronDown, Crosshair, ScanLine, Stethoscope } from 'lucide-react';
import { useAnatomyStore } from '../store/useAnatomyStore';
import { ORGAN_REGISTRY } from '../data/organRegistry';

export const StructureInspectorCard: React.FC = () => {
  const activeOrganId = useAnatomyStore((s) => s.activeOrganId);
  const selectedStructureId = useAnatomyStore((s) => s.selectedStructureId);
  const setSelectedStructure = useAnatomyStore((s) => s.setSelectedStructure);
  const [dropdownOpen, setDropdownOpen] = React.useState(false);

  const organ = ORGAN_REGISTRY[activeOrganId];
  const selected = selectedStructureId ? organ.structureMap[selectedStructureId] : null;

  return (
    <div className="border-b border-slate-200/80 pb-4 mb-4">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
        <div className="flex items-center gap-2 min-w-0">
          <Crosshair className="w-4 h-4 text-[#0b57d0] shrink-0" />
          <div className="min-w-0">
            <h2 className="text-sm font-semibold text-slate-900 truncate">
              {selected ? selected.name : `Vista Global — ${organ.name}`}
            </h2>
            <p className="text-xs text-slate-500 italic truncate">
              {selected
                ? selected.latinName
                : 'Haz clic en una estructura del modelo 3D o selecciónala'}
            </p>
          </div>
        </div>

        {/* Selector desplegable institucional Ateneo+ (sin <select> nativo) */}
        <div className="relative">
          <button
            type="button"
            onClick={() => setDropdownOpen((v) => !v)}
            className="px-3 py-1.5 rounded-full border border-slate-200/70 bg-white/55 hover:bg-white/90 text-xs font-medium text-[#0b57d0] flex items-center gap-1.5 transition-colors cursor-pointer"
          >
            <span>Estructuras ({organ.structures.length})</span>
            <ChevronDown
              className={`w-3.5 h-3.5 transition-transform ${
                dropdownOpen ? 'rotate-180' : ''
              }`}
            />
          </button>

          {dropdownOpen && (
            <div className="absolute right-0 mt-1.5 w-72 max-h-72 overflow-y-auto bg-white rounded-[20px] shadow-xl border border-slate-100 py-1.5 z-30">
              <button
                type="button"
                onClick={() => {
                  setSelectedStructure(null);
                  setDropdownOpen(false);
                }}
                className={`w-full text-left px-3.5 py-2 text-xs transition-colors cursor-pointer ${
                  !selectedStructureId
                    ? 'bg-blue-50/70 font-semibold text-[#0b57d0]'
                    : 'text-slate-700 hover:bg-slate-50'
                }`}
              >
                Vista Global — {organ.name}
              </button>
              {organ.structures.map((item) => {
                const active = item.id === selectedStructureId;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => {
                      setSelectedStructure(item.id);
                      setDropdownOpen(false);
                    }}
                    className={`w-full text-left px-3.5 py-2 text-xs transition-colors cursor-pointer ${
                      active
                        ? 'bg-blue-50/70 font-semibold text-[#0b57d0]'
                        : 'text-slate-700 hover:bg-slate-50'
                    }`}
                  >
                    <div className="font-medium">{item.name}</div>
                    <div className="text-[11px] text-slate-400 italic">{item.latinName}</div>
                  </button>
                );
              })}
            </div>
          )}
        </div>
      </div>

      {selected && (
        <div className="space-y-2.5">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-x-4 gap-y-2 text-xs text-slate-600 leading-relaxed">
            <div>
              <span className="font-semibold text-slate-800">Anatomía: </span>
              {selected.summary}
            </div>
            <div>
              <span className="font-semibold text-slate-800">Fisiología: </span>
              {selected.hemodynamics}
            </div>
            <div>
              <span className="font-semibold text-slate-800">Irrigación / Inervación: </span>
              {selected.bloodSupply}
            </div>
            <div>
              <span className="font-semibold text-slate-800">Correlación clínica: </span>
              {selected.clinicalCorrelation}
            </div>
          </div>

          {/* Puente 3D <-> Semiología / Radiografía 2D (Sistema Respiratorio) */}
          {(selected.radiology || selected.auscultationZone) && (
            <div className="pt-2 border-t border-slate-100 grid grid-cols-1 sm:grid-cols-2 gap-2.5 text-xs">
              {selected.radiology && (
                <div className="flex items-start gap-2 text-slate-700">
                  <ScanLine className="w-4 h-4 text-[#0b57d0] shrink-0 mt-0.5" />
                  <div>
                    <span className="font-semibold text-slate-900">
                      Correlación {selected.radiology.projection}:{' '}
                    </span>
                    <span>{selected.radiology.silhouetteSign}. </span>
                    <span className="text-slate-500">{selected.radiology.typicalFinding}</span>
                  </div>
                </div>
              )}
              {selected.auscultationZone && (
                <div className="flex items-start gap-2 text-slate-700">
                  <Stethoscope className="w-4 h-4 text-cyan-600 shrink-0 mt-0.5" />
                  <div>
                    <span className="font-semibold text-slate-900">Foco de auscultación: </span>
                    <span>{selected.auscultationZone}</span>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
};

export default StructureInspectorCard;
