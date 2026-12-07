import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, act } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import AnatomyStudioPage from '../modules/anatomy/pages/AnatomyStudioPage';
import { useAnatomyStore } from '../modules/anatomy/store/useAnatomyStore';

// Mock del canvas WebGL 3D multi-órgano para pruebas determinísticas en jsdom
vi.mock('../modules/anatomy/components/Organ3DCanvas', () => ({
  default: ({ organId }: { organId?: string }) => (
    <div data-testid="mock-organ-3d-canvas">Órgano 3D Mock: {organId ?? 'heart'}</div>
  ),
}));

vi.mock('../modules/anatomy/api/anatomyApi', () => ({
  getAnatomyEngineStatus: vi.fn().mockResolvedValue({
    llm_configured: true,
    provider: 'gemini',
    primary_model: 'gemini-3.8-flash',
    active_model: 'gemini-3.8-flash',
    circuit_status: 'OPERATIONAL',
    rag_available: true,
  }),
  streamAnatomyTutorTurn: vi.fn(),
  sendAnatomyTelemetryBatch: vi.fn().mockResolvedValue(undefined),
  generateAnatomyQuizQuestion: vi.fn().mockImplementation((organId: string) =>
    Promise.resolve({
      question_id: organId === 'lungs' ? 'lungs_q_01' : 'heart_q_01',
      organ_id: organId,
      clinical_vignette:
        organId === 'lungs'
          ? 'Paciente de 34 años con tos de 4 semanas y cavitación apical derecha.'
          : 'Varón de 58 años con elevación del ST en V1-V4.',
      prompt: 'Selecciona en el 3D la estructura comprometida.',
      hint: 'Revisa las capas internas.',
      difficulty: 'Intermedio',
      gpc_reference: 'GPC Ecuador',
    })
  ),
  evaluateAnatomyQuizAnswer: vi.fn(),
}));

describe('AnatomyStudioPage Multi-Órgano (Corazón + Sistema Respiratorio)', () => {
  beforeEach(() => {
    useAnatomyStore.getState().resetStudio('heart');
  });

  it('renderiza el estudio del Corazón Humano con retorno al catálogo por defecto', () => {
    render(
      <MemoryRouter initialEntries={['/anatomy/heart']}>
        <Routes>
          <Route path="/anatomy/:organId" element={<AnatomyStudioPage />} />
        </Routes>
      </MemoryRouter>
    );

    expect(screen.getByText(/Estudio Anatómico 3D — Corazón Humano/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Volver al Catálogo de Casos/i })).toBeInTheDocument();
    expect(screen.getByTestId('mock-organ-3d-canvas')).toHaveTextContent('heart');
  });

  it('renderiza el Sistema Respiratorio en /anatomy/lungs con controles de auscultación y correlación Rx', () => {
    render(
      <MemoryRouter initialEntries={['/anatomy/lungs']}>
        <Routes>
          <Route path="/anatomy/:organId" element={<AnatomyStudioPage />} />
        </Routes>
      </MemoryRouter>
    );

    expect(screen.getByText(/Estudio Anatómico 3D — Sistema Respiratorio/i)).toBeInTheDocument();
    expect(screen.getByTestId('mock-organ-3d-canvas')).toHaveTextContent('lungs');
    expect(screen.getByRole('button', { name: /Auscultar/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /NAC Lobar/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /TB Apical/i })).toBeInTheDocument();
  });

  it('muestra el botón de retorno al Hospital 3D cuando proviene de hospital-3d', () => {
    render(
      <MemoryRouter initialEntries={['/anatomy/lungs?from=hospital-3d']}>
        <Routes>
          <Route path="/anatomy/:organId" element={<AnatomyStudioPage />} />
        </Routes>
      </MemoryRouter>
    );

    expect(screen.getByRole('button', { name: /Volver al Hospital 3D/i })).toBeInTheDocument();
  });

  it('aplica directivas espaciales 3D, neumotórax (activa pleura), despiece y aislamiento en el store', () => {
    useAnatomyStore.getState().setActiveOrgan('lungs');
    useAnatomyStore.getState().setPathologyMode('neumotorax_der');
    expect(useAnatomyStore.getState().visibleLayers.pleura).toBe(true);
    expect(useAnatomyStore.getState().respiratoryRate).toBe(30);

    useAnatomyStore.getState().applyDirectives([
      { action: 'focus_structure', target: 'Lung_RUL' },
      { action: 'set_explode', value: 0.85 },
      { action: 'set_isolate', value: true },
      { action: 'set_rr', value: 24 },
    ]);

    const state = useAnatomyStore.getState();
    expect(state.selectedStructureId).toBe('Lung_RUL');
    expect(state.explodeAmount).toBe(0.85);
    expect(state.isolateSelected).toBe(true);
    expect(state.respiratoryRate).toBe(24);
  });

  it('permite cambiar entre Corazón y Sistema Respiratorio y activar Modo Socrático', async () => {
    render(
      <MemoryRouter initialEntries={['/anatomy/heart']}>
        <Routes>
          <Route path="/anatomy/:organId" element={<AnatomyStudioPage />} />
        </Routes>
      </MemoryRouter>
    );

    fireEvent.click(screen.getByRole('button', { name: /Modo Socrático/i }));
    expect(useAnatomyStore.getState().socraticMode).toBe(true);

    // Selector de modo de conocimiento: Auto -> Anatomía (independiente) -> GPC (RAG v4)
    expect(useAnatomyStore.getState().knowledgeMode).toBe('auto');
    fireEvent.click(screen.getByRole('button', { name: /^Anatomía$/i }));
    expect(useAnatomyStore.getState().knowledgeMode).toBe('anatomy_only');
    fireEvent.click(screen.getByRole('button', { name: /^GPC$/i }));
    expect(useAnatomyStore.getState().knowledgeMode).toBe('gpc_rag');
    fireEvent.click(screen.getByRole('button', { name: /^Auto$/i }));
    expect(useAnatomyStore.getState().knowledgeMode).toBe('auto');

    fireEvent.click(screen.getByRole('tab', { name: /Sistema Respiratorio/i }));
    expect(await screen.findByText(/Estudio Anatómico 3D — Sistema Respiratorio/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Práctica en el 3D/i }));
    expect(
      await screen.findByText(/Paciente de 34 años con tos de 4 semanas y cavitación apical derecha/i)
    ).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: /Banco Validado/i })).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: /Generar con IA/i })).toBeInTheDocument();
  });

  it('oculta la ficha anatómica en Práctica 3D para preservar la integridad evaluativa y elimina jerga interna', async () => {
    render(
      <MemoryRouter initialEntries={['/anatomy/heart']}>
        <Routes>
          <Route path="/anatomy/:organId" element={<AnatomyStudioPage />} />
        </Routes>
      </MemoryRouter>
    );

    expect(screen.queryByText(/Andamiaje espacial bidireccional/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Tutor IA conectado/i)).not.toBeInTheDocument();

    act(() => {
      useAnatomyStore.getState().setSelectedStructure('Heart_Coronary_LAD');
    });
    expect(await screen.findByRole('button', { name: /Ver ficha anatómica/i })).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Práctica en el 3D/i }));
    expect(
      await screen.findByText(/Modo evaluación: ficha anatómica oculta durante la práctica/i)
    ).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Ver ficha anatómica/i })).not.toBeInTheDocument();
  });
});
