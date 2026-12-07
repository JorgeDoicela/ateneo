import { create } from 'zustand';
import type {
  AnatomyKnowledgeMode,
  AnatomyStudioTab,
  OrganId,
  PathologyMode,
  SpatialDirective,
} from '../types/anatomy';
import { ORGAN_REGISTRY } from '../data/organRegistry';

interface AnatomyState {
  activeOrganId: OrganId;
  selectedStructureId: string | null;
  hoveredStructureId: string | null;
  bpm: number;
  respiratoryRate: number;
  isPlaying: boolean;
  cutawayActive: boolean;
  xrayMode: boolean;
  explodeAmount: number;
  isolateSelected: boolean;
  showExplodeLabels: boolean;
  socraticMode: boolean;
  knowledgeMode: AnatomyKnowledgeMode;
  auscultationActive: boolean;
  interactionMode: 'rotate' | 'pan';
  pathologyMode: PathologyMode;
  activeTab: AnatomyStudioTab;
  pendingTutorPrompt: string | null;
  visibleLayers: Record<string, boolean>;
  cameraResetTrigger: number;

  setActiveOrgan: (organId: OrganId) => void;
  setSelectedStructure: (id: string | null) => void;
  setHoveredStructure: (id: string | null) => void;
  setBpm: (bpm: number) => void;
  setRespiratoryRate: (rr: number) => void;
  setActiveRate: (rate: number) => void;
  togglePlaying: () => void;
  setCutawayActive: (active: boolean) => void;
  toggleXrayMode: () => void;
  setExplodeAmount: (amount: number) => void;
  toggleExplode: () => void;
  toggleIsolateSelected: () => void;
  toggleExplodeLabels: () => void;
  toggleSocraticMode: () => void;
  setKnowledgeMode: (mode: AnatomyKnowledgeMode) => void;
  toggleAuscultation: () => void;
  setAuscultationActive: (active: boolean) => void;
  toggleInteractionMode: () => void;
  setPathologyMode: (mode: PathologyMode) => void;
  setActiveTab: (tab: AnatomyStudioTab) => void;
  setPendingTutorPrompt: (prompt: string | null) => void;
  toggleLayer: (layer: string) => void;
  triggerCameraReset: () => void;
  applyDirectives: (directives: SpatialDirective[]) => void;
  resetStudio: (organId?: OrganId) => void;
}

export const useAnatomyStore = create<AnatomyState>((set) => ({
  activeOrganId: 'heart',
  selectedStructureId: null,
  hoveredStructureId: null,
  bpm: 72,
  respiratoryRate: 16,
  isPlaying: true,
  cutawayActive: false,
  xrayMode: false,
  explodeAmount: 0,
  isolateSelected: false,
  showExplodeLabels: false,
  socraticMode: false,
  knowledgeMode: 'auto',
  auscultationActive: false,
  interactionMode: 'rotate',
  pathologyMode: 'normal',
  activeTab: 'tutor',
  pendingTutorPrompt: null,
  visibleLayers: { ...ORGAN_REGISTRY.heart.defaultLayers },
  cameraResetTrigger: 0,

  setActiveOrgan: (organId) => {
    const entry = ORGAN_REGISTRY[organId] ?? ORGAN_REGISTRY.heart;
    set({
      activeOrganId: entry.id,
      selectedStructureId: null,
      hoveredStructureId: null,
      pathologyMode: 'normal',
      bpm: ORGAN_REGISTRY.heart.defaultRate,
      respiratoryRate: ORGAN_REGISTRY.lungs.defaultRate,
      cutawayActive: false,
      xrayMode: false,
      explodeAmount: 0,
      isolateSelected: false,
      showExplodeLabels: false,
      auscultationActive: false,
      visibleLayers: { ...entry.defaultLayers },
      cameraResetTrigger: 0,
    });
  },

  setSelectedStructure: (id) =>
    set((state) => {
      if (!id) return { selectedStructureId: null, isolateSelected: false };
      const nextLayers = { ...state.visibleLayers };
      let nextCutaway = state.cutawayActive;

      if (id === 'Heart_Conduction_System') {
        nextLayers.conduction = true;
      }
      if (id.startsWith('Heart_Valve_') || id === 'Heart_Septum') {
        nextLayers.valves = true;
        if (state.explodeAmount < 0.25) {
          nextCutaway = true;
        }
      }
      if (id.startsWith('Lung_Pleura_')) {
        nextLayers.pleura = true;
      }
      return {
        selectedStructureId: id,
        visibleLayers: nextLayers,
        cutawayActive: nextCutaway,
      };
    }),

  setHoveredStructure: (id) => set({ hoveredStructureId: id }),

  setBpm: (bpm) => set({ bpm: Math.max(35, Math.min(180, Math.round(bpm))) }),

  setRespiratoryRate: (rr) =>
    set({ respiratoryRate: Math.max(8, Math.min(38, Math.round(rr))) }),

  setActiveRate: (rate) =>
    set((state) =>
      state.activeOrganId === 'lungs'
        ? { respiratoryRate: Math.max(8, Math.min(38, Math.round(rate))) }
        : { bpm: Math.max(35, Math.min(180, Math.round(rate))) }
    ),

  togglePlaying: () => set((state) => ({ isPlaying: !state.isPlaying })),

  setCutawayActive: (active) => set({ cutawayActive: active }),

  toggleXrayMode: () => set((state) => ({ xrayMode: !state.xrayMode })),

  setExplodeAmount: (amount) =>
    set((state) => {
      const clamped = Math.max(0, Math.min(1, amount));
      const nextLayers = { ...state.visibleLayers };
      if (clamped >= 0.35) {
        if (state.activeOrganId === 'heart') {
          nextLayers.conduction = true;
          nextLayers.valves = true;
        } else if (state.activeOrganId === 'lungs') {
          nextLayers.airways = true;
          nextLayers.vessels = true;
        }
      }
      return {
        explodeAmount: clamped,
        visibleLayers: nextLayers,
      };
    }),

  toggleExplode: () =>
    set((state) => {
      const nextAmount = state.explodeAmount > 0.15 ? 0 : 0.85;
      const nextLayers = { ...state.visibleLayers };
      if (nextAmount > 0.35) {
        if (state.activeOrganId === 'heart') {
          nextLayers.conduction = true;
          nextLayers.valves = true;
        } else if (state.activeOrganId === 'lungs') {
          nextLayers.airways = true;
          nextLayers.vessels = true;
        }
      }
      return {
        explodeAmount: nextAmount,
        visibleLayers: nextLayers,
        showExplodeLabels: nextAmount > 0.15 ? state.showExplodeLabels : false,
      };
    }),

  toggleIsolateSelected: () =>
    set((state) => ({
      isolateSelected: state.selectedStructureId ? !state.isolateSelected : false,
    })),

  toggleExplodeLabels: () =>
    set((state) => ({ showExplodeLabels: !state.showExplodeLabels })),

  toggleSocraticMode: () =>
    set((state) => ({ socraticMode: !state.socraticMode })),

  setKnowledgeMode: (mode) => set({ knowledgeMode: mode }),

  toggleAuscultation: () =>
    set((state) => ({ auscultationActive: !state.auscultationActive })),

  setAuscultationActive: (active) => set({ auscultationActive: active }),

  toggleInteractionMode: () =>
    set((state) => ({
      interactionMode: state.interactionMode === 'rotate' ? 'pan' : 'rotate',
    })),

  setPathologyMode: (mode) =>
    set((state) => {
      const organ = ORGAN_REGISTRY[state.activeOrganId];
      const preset = organ.pathologies.find((p) => p.id === mode);
      const nextLayers = { ...state.visibleLayers };

      if (mode === 'neumotorax_der') {
        nextLayers.pleura = true;
      }

      return {
        pathologyMode: mode,
        bpm: state.activeOrganId === 'heart' && preset ? preset.defaultRate : state.bpm,
        respiratoryRate:
          state.activeOrganId === 'lungs' && preset
            ? preset.defaultRate
            : state.respiratoryRate,
        cutawayActive: mode === 'valvulopatia_aortica' ? true : state.cutawayActive,
        visibleLayers: nextLayers,
      };
    }),

  setActiveTab: (tab) => set({ activeTab: tab }),

  setPendingTutorPrompt: (prompt) => set({ pendingTutorPrompt: prompt }),

  toggleLayer: (layer) =>
    set((state) => ({
      visibleLayers: {
        ...state.visibleLayers,
        [layer]: !state.visibleLayers[layer],
      },
    })),

  triggerCameraReset: () =>
    set((state) => ({
      cameraResetTrigger: state.cameraResetTrigger + 1,
      selectedStructureId: null,
      isolateSelected: false,
    })),

  applyDirectives: (directives) => {
    if (!directives || directives.length === 0) return;
    set((state) => {
      const organ = ORGAN_REGISTRY[state.activeOrganId];
      const next: Partial<AnatomyState> = {};
      const nextLayers = { ...state.visibleLayers };

      for (const dir of directives) {
        if (dir.action === 'focus_structure' && dir.target) {
          next.selectedStructureId = dir.target;
          if (dir.target === 'Heart_Conduction_System') {
            nextLayers.conduction = true;
          }
          if (dir.target.startsWith('Heart_Valve_') || dir.target === 'Heart_Septum') {
            next.cutawayActive = true;
            nextLayers.valves = true;
          }
          if (dir.target.startsWith('Lung_Pleura_')) {
            nextLayers.pleura = true;
          }
        } else if (dir.action === 'set_cutaway' && typeof dir.value === 'boolean') {
          next.cutawayActive = dir.value;
        } else if (dir.action === 'set_bpm' && typeof dir.value === 'number') {
          next.bpm = Math.max(35, Math.min(180, Math.round(dir.value)));
        } else if (dir.action === 'set_rr' && typeof dir.value === 'number') {
          next.respiratoryRate = Math.max(8, Math.min(38, Math.round(dir.value)));
        } else if (
          dir.action === 'set_pathology' &&
          typeof dir.value === 'string' &&
          organ.pathologies.some((p) => p.id === dir.value)
        ) {
          next.pathologyMode = dir.value as PathologyMode;
          if (dir.value === 'neumotorax_der') {
            nextLayers.pleura = true;
          }
        } else if (
          dir.action === 'toggle_layer' &&
          dir.target &&
          dir.target in nextLayers &&
          typeof dir.value === 'boolean'
        ) {
          nextLayers[dir.target] = dir.value;
        } else if (dir.action === 'set_explode' && typeof dir.value === 'number') {
          const clamped = Math.max(0, Math.min(1, dir.value));
          next.explodeAmount = clamped;
          if (clamped >= 0.35 && state.activeOrganId === 'heart') {
            nextLayers.conduction = true;
            nextLayers.valves = true;
          }
        } else if (dir.action === 'set_isolate' && typeof dir.value === 'boolean') {
          next.isolateSelected = dir.value;
        }
      }

      next.visibleLayers = nextLayers;
      return next;
    });
  },

  resetStudio: (organId) =>
    set((state) => {
      const targetId = organId ?? state.activeOrganId;
      const entry = ORGAN_REGISTRY[targetId] ?? ORGAN_REGISTRY.heart;
      return {
        activeOrganId: entry.id,
        selectedStructureId: null,
        hoveredStructureId: null,
        bpm: ORGAN_REGISTRY.heart.defaultRate,
        respiratoryRate: ORGAN_REGISTRY.lungs.defaultRate,
        isPlaying: true,
        cutawayActive: false,
        xrayMode: false,
        explodeAmount: 0,
        isolateSelected: false,
        showExplodeLabels: false,
        auscultationActive: false,
        pathologyMode: 'normal',
        activeTab: 'tutor',
        pendingTutorPrompt: null,
        visibleLayers: { ...entry.defaultLayers },
      };
    }),
}));
