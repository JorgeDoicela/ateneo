import React, { useEffect, useMemo, useRef, useState } from 'react';
import { useAnatomyStore } from '../store/useAnatomyStore';
import { ORGAN_REGISTRY } from '../data/organRegistry';

export const StructureInspectorCard: React.FC = () => {
  const activeOrganId = useAnatomyStore((s) => s.activeOrganId);
  const activeTab = useAnatomyStore((s) => s.activeTab);
  const selectedStructureId = useAnatomyStore((s) => s.selectedStructureId);
  const setSelectedStructure = useAnatomyStore((s) => s.setSelectedStructure);

  const [dropdownOpen, setDropdownOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [detailsExpanded, setDetailsExpanded] = useState(false);
  const dropdownRef = useRef<HTMLDivElement | null>(null);

  const organ = ORGAN_REGISTRY[activeOrganId];
  const selected = selectedStructureId ? organ.structureMap[selectedStructureId] : null;
  const isEvaluationMode = activeTab === 'quiz';

  // Cerrar dropdown al hacer clic fuera o presionar Escape (Estándar institucional Ateneo+)
  useEffect(() => {
    if (!dropdownOpen) return;
    const handleClickOutside = (event: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
        setDropdownOpen(false);
      }
    };
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setDropdownOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, [dropdownOpen]);

  // Al cambiar de órgano o entrar a evaluación, colapsar detalles y limpiar búsqueda
  useEffect(() => {
    setDropdownOpen(false);
    setSearchQuery('');
    setDetailsExpanded(false);
  }, [activeOrganId, isEvaluationMode]);

  const groupedStructures = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    const filtered = q
      ? organ.structures.filter(
          (item) =>
            item.name.toLowerCase().includes(q) ||
            item.latinName.toLowerCase().includes(q)
        )
      : organ.structures;

    const groups: Array<{ layerKey: string; label: string; items: typeof filtered }> = [];
    for (const layerKey of organ.layerOrder) {
      const items = filtered.filter((s) => s.layer === layerKey);
      if (items.length > 0) {
        groups.push({
          layerKey,
          label: organ.layerLabels[layerKey] ?? layerKey,
          items,
        });
      }
    }
    const categorizedIds = new Set(groups.flatMap((g) => g.items.map((i) => i.id)));
    const remaining = filtered.filter((s) => !categorizedIds.has(s.id));
    if (remaining.length > 0) {
      groups.push({ layerKey: 'other', label: 'Otras estructuras', items: remaining });
    }
    return groups;
  }, [organ, searchQuery]);

  return (
    <div className="border-b border-slate-200/60 pb-3.5 mb-3.5 shrink-0">
      <div className="flex items-center justify-between gap-2">
        <div className="min-w-0">
          <h2 className="text-sm font-semibold text-slate-900 truncate">
            {selected ? selected.name : `Vista Global — ${organ.name}`}
          </h2>
          <p className="text-xs text-slate-500 truncate">
            {selected ? (
              <span className="italic">{selected.latinName}</span>
            ) : (
              'Selecciona una estructura en el modelo 3D'
            )}
          </p>
        </div>

        {/* Selector desplegable institucional Ateneo+ (sin <select> nativo) */}
        <div ref={dropdownRef} className="relative shrink-0">
          <button
            type="button"
            aria-haspopup="listbox"
            aria-expanded={dropdownOpen}
            onClick={() => setDropdownOpen((v) => !v)}
            className="px-3 py-1.5 rounded-full border border-slate-200/80 bg-white/80 hover:bg-white text-xs font-medium text-[#0b57d0] shadow-2xs transition-colors cursor-pointer"
          >
            Estructuras ({organ.structures.length})
          </button>

          {dropdownOpen && (
            <div
              role="listbox"
              aria-label={`Estructuras de ${organ.name}`}
              className="absolute right-0 mt-1.5 w-72 max-h-80 flex flex-col bg-white rounded-[22px] shadow-xl border border-slate-100 overflow-hidden z-30"
            >
              <div className="p-2 border-b border-slate-100">
                <div className="px-3 py-1.5 rounded-full bg-slate-50 border border-slate-200/70 focus-within:border-[#0b57d0] focus-within:bg-white transition-colors">
                  <input
                    type="text"
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    placeholder="Buscar estructura..."
                    aria-label="Buscar estructura anatómica"
                    className="w-full bg-transparent text-xs text-slate-800 placeholder:text-slate-400 focus:outline-none"
                  />
                </div>
              </div>

              <div className="overflow-y-auto py-1.5 flex-1">
                {!searchQuery.trim() && (
                  <button
                    type="button"
                    role="option"
                    aria-selected={!selectedStructureId}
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
                )}

                {groupedStructures.length === 0 ? (
                  <p className="px-3.5 py-4 text-xs text-slate-400 text-center">
                    Sin coincidencias para "{searchQuery}"
                  </p>
                ) : (
                  groupedStructures.map((group) => (
                    <div key={group.layerKey} className="mt-1">
                      <div className="px-3.5 py-1 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                        {group.label}
                      </div>
                      {group.items.map((item) => {
                        const active = item.id === selectedStructureId;
                        return (
                          <button
                            key={item.id}
                            type="button"
                            role="option"
                            aria-selected={active}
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
                            <div className="font-medium truncate">{item.name}</div>
                            <div className="text-[11px] text-slate-400 italic truncate">
                              {item.latinName}
                            </div>
                          </button>
                        );
                      })}
                    </div>
                  ))
                )}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Integridad de evaluación: en Práctica 3D la ficha clínica permanece oculta */}
      {isEvaluationMode ? (
        <p className="mt-2 text-[11px] text-slate-500">
          Modo evaluación: ficha anatómica oculta durante la práctica.
        </p>
      ) : (
        selected && (
          <div className="mt-2.5">
            <button
              type="button"
              onClick={() => setDetailsExpanded((v) => !v)}
              className="text-[11px] font-medium text-[#0b57d0] hover:underline cursor-pointer"
            >
              {detailsExpanded ? 'Ocultar ficha anatómica' : 'Ver ficha anatómica'}
            </button>

            {detailsExpanded && (
              <div className="mt-2 space-y-2.5 max-h-44 overflow-y-auto pr-1">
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

                {(selected.radiology || selected.auscultationZone) && (
                  <div className="pt-2 border-t border-slate-100 grid grid-cols-1 sm:grid-cols-2 gap-2.5 text-xs">
                    {selected.radiology && (
                      <div className="text-slate-700">
                        <span className="font-semibold text-slate-900">
                          Correlación {selected.radiology.projection}:{' '}
                        </span>
                        <span>{selected.radiology.silhouetteSign}. </span>
                        <span className="text-slate-500">{selected.radiology.typicalFinding}</span>
                      </div>
                    )}
                    {selected.auscultationZone && (
                      <div className="text-slate-700">
                        <span className="font-semibold text-slate-900">Foco de auscultación: </span>
                        <span>{selected.auscultationZone}</span>
                      </div>
                    )}
                  </div>
                )}
              </div>
            )}
          </div>
        )
      )}
    </div>
  );
};

export default StructureInspectorCard;
