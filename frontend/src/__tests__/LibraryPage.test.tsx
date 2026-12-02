import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import LibraryPage from '../modules/library/pages/LibraryPage';
import { libraryService } from '../modules/library/services/libraryService';
import type { LibraryCatalogResponse, LibrarySearchResponse } from '../modules/library/types/library';

vi.mock('../modules/library/services/libraryService', () => ({
  resolveStaticPdfUrl: (url: string) => `http://localhost:8000${url}`,
  libraryService: {
    getLevels: vi.fn(),
    getDocuments: vi.fn(),
    getDocumentById: vi.fn(),
    semanticSearch: vi.fn(),
  },
}));

const MOCK_CATALOG: LibraryCatalogResponse = {
  schema_version: '1.0.0',
  country: 'Ecuador',
  issuer_authority: 'Ministerio de Salud Pública del Ecuador (MSP)',
  total_documents: 2,
  total_pages: 434,
  available_areas: ['Salud Pública y Bioética', 'Ginecología y Obstetricia'],
  levels: [
    {
      level: 1,
      code: 'ciclo_basico',
      name: 'Ciclo Básico y Salud Pública',
      semester_range: '1.º – 3.º Semestre',
      short_label: 'Nivel 1 · Sem. 1–3',
      description: 'Fundamentos del Sistema Nacional de Salud y bioética.',
      document_count: 1,
      total_pages: 353,
      areas: ['Salud Pública y Bioética'],
    },
    {
      level: 4,
      code: 'internado_caces',
      name: 'Internado Rotativo y CACES',
      semester_range: '11.º – 12.º Semestre',
      short_label: 'Nivel 4 · Sem. 11–12',
      description: 'Emergencias críticas obstétricas y preparación CACES.',
      document_count: 1,
      total_pages: 81,
      areas: ['Ginecología y Obstetricia'],
    },
  ],
  documents: [
    {
      id: 'doc_manual_inmunizaciones_msp',
      title: 'Manual de Inmunizaciones para la Salud — Estrategia Nacional (ENI)',
      subtitle: 'Esquema Nacional de Vacunación de Ecuador y cadena de frío.',
      filename: 'Manual_Inmunizaciones_MSP_Ecuador.pdf',
      relative_path: '00_fundamentos_preclinico/Manual_Inmunizaciones_MSP_Ecuador.pdf',
      pdf_url: '/static/pdfs/00_fundamentos_preclinico/Manual_Inmunizaciones_MSP_Ecuador.pdf',
      available_on_disk: true,
      level: 1,
      level_name: 'Ciclo Básico y Salud Pública',
      semester_range: '1.º – 3.º Semestre',
      area: 'Salud Pública y Bioética',
      issuer: 'Ministerio de Salud Pública del Ecuador (MSP)',
      country: 'Ecuador',
      year: 2025,
      pages: 353,
      size_mb: 3.91,
      cie10_codes: ['Z23'],
      competencies: ['Esquema Nacional de Vacunación'],
      related_case_ids: [],
      related_cases: [],
      rag_indexed: false,
    },
    {
      id: 'doc_gpc_trastornos_hipertensivos_embarazo',
      title: 'Trastornos Hipertensivos del Embarazo — Preeclampsia y Eclampsia (GPC Ecuador)',
      subtitle: 'Criterios de severidad, Clave Azul y sulfato de magnesio.',
      filename: 'MSP_Trastornos-hipertensivos-del-embarazo-con-portada-3.pdf',
      relative_path: '01_urgencias_obstetricas/MSP_Trastornos-hipertensivos-del-embarazo-con-portada-3.pdf',
      pdf_url: '/static/pdfs/01_urgencias_obstetricas/MSP_Trastornos-hipertensivos-del-embarazo-con-portada-3.pdf',
      available_on_disk: true,
      level: 4,
      level_name: 'Internado Rotativo y CACES',
      semester_range: '11.º – 12.º Semestre',
      area: 'Ginecología y Obstetricia',
      issuer: 'Ministerio de Salud Pública del Ecuador (MSP)',
      country: 'Ecuador',
      year: 2016,
      pages: 81,
      size_mb: 1.71,
      cie10_codes: ['O14', 'O15'],
      competencies: ['Clave Azul Obstétrica', 'Sulfato de magnesio'],
      related_case_ids: ['case_preeclampsia_01'],
      related_cases: [
        {
          id: 'case_preeclampsia_01',
          titulo: 'Gestante con Trastorno Hipertensivo',
          categoria: 'Ginecología y Obstetricia',
          dificultad: 'Alta',
        },
      ],
      rag_indexed: true,
    },
  ],
};

function renderPage() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <LibraryPage />
      </MemoryRouter>
    </QueryClientProvider>
  );
}

describe('LibraryPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(libraryService.getDocuments).mockResolvedValue(MOCK_CATALOG);
  });

  it('renderiza documentos oficiales y filtra por nivel académico', async () => {
    renderPage();

    expect(
      await screen.findByText(/Manual de Inmunizaciones para la Salud/i)
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Trastornos Hipertensivos del Embarazo/i)
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Nivel 1 · Sem\. 1–3/i }));

    expect(screen.getByText(/Manual de Inmunizaciones para la Salud/i)).toBeInTheDocument();
    expect(
      screen.queryByText(/Trastornos Hipertensivos del Embarazo/i)
    ).not.toBeInTheDocument();
  });

  it('abre el visor PDF modal al hacer clic en Leer PDF Oficial y ejecuta búsqueda semántica IA', async () => {
    const mockSearch: LibrarySearchResponse = {
      query: 'sulfato de magnesio',
      engine: 'Ateneo-BGE-M3 v3 + BM25 + RRF',
      level_filter: null,
      total_hits: 1,
      hits: [
        {
          chunk_id: 'c_1',
          document_id: 'doc_gpc_trastornos_hipertensivos_embarazo',
          document_title: 'Trastornos Hipertensivos del Embarazo — Preeclampsia y Eclampsia (GPC Ecuador)',
          filename: 'MSP_Trastornos-hipertensivos-del-embarazo-con-portada-3.pdf',
          level: 4,
          level_name: 'Internado Rotativo y CACES',
          semester_range: '11.º – 12.º Semestre',
          area: 'Ginecología y Obstetricia',
          page: 32,
          score: 0.0321,
          snippet: 'Administrar sulfato de magnesio esquema Zuspan en preeclampsia severa.',
          pdf_url: '/static/pdfs/01_urgencias_obstetricas/MSP_Trastornos-hipertensivos-del-embarazo-con-portada-3.pdf',
          pdf_page_url: '/static/pdfs/01_urgencias_obstetricas/MSP_Trastornos-hipertensivos-del-embarazo-con-portada-3.pdf#page=32',
        },
      ],
    };
    vi.mocked(libraryService.semanticSearch).mockResolvedValue(mockSearch);

    renderPage();
    await screen.findByText(/Manual de Inmunizaciones para la Salud/i);

    const searchInput = screen.getByLabelText(/Buscar documentos o realizar consulta clínica/i);
    fireEvent.change(searchInput, { target: { value: 'sulfato de magnesio' } });
    fireEvent.click(screen.getByRole('button', { name: /Buscar en textos con IA/i }));

    await waitFor(() => {
      expect(screen.getByText(/Abrir en pág\. 32/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Abrir en pág\. 32/i }));
    expect(screen.getByRole('dialog')).toBeInTheDocument();
    expect(screen.getByText(/Abierto en pág\. 32/i)).toBeInTheDocument();
  });
});
