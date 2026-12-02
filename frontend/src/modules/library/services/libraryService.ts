import { httpClient, API_URL } from '../../../core/http/httpClient';
import type {
  AcademicLevelSummary,
  LibraryCatalogResponse,
  LibraryDocument,
  LibrarySearchResponse,
} from '../types/library';

export interface LibraryQueryParams {
  level?: number | null;
  area?: string | null;
  q?: string;
  ragOnly?: boolean;
}

export function resolveStaticPdfUrl(pdfUrl: string): string {
  if (!pdfUrl) return '';
  if (pdfUrl.startsWith('http://') || pdfUrl.startsWith('https://')) {
    return pdfUrl;
  }
  const base = API_URL ? API_URL.replace(/\/$/, '') : '';
  return `${base}${pdfUrl.startsWith('/') ? pdfUrl : `/${pdfUrl}`}`;
}

export const libraryService = {
  async getLevels(): Promise<AcademicLevelSummary[]> {
    const res = await httpClient.get<AcademicLevelSummary[]>('/api/library/levels');
    return res.data;
  },

  async getDocuments(params: LibraryQueryParams = {}): Promise<LibraryCatalogResponse> {
    const search = new URLSearchParams();
    if (params.level !== undefined && params.level !== null) {
      search.set('level', String(params.level));
    }
    if (params.area) {
      search.set('area', params.area);
    }
    if (params.q && params.q.trim()) {
      search.set('q', params.q.trim());
    }
    if (params.ragOnly) {
      search.set('rag_only', 'true');
    }
    const qs = search.toString();
    const res = await httpClient.get<LibraryCatalogResponse>(
      `/api/library/documents${qs ? `?${qs}` : ''}`
    );
    return res.data;
  },

  async getDocumentById(docId: string): Promise<LibraryDocument> {
    const res = await httpClient.get<LibraryDocument>(`/api/library/documents/${encodeURIComponent(docId)}`);
    return res.data;
  },

  async semanticSearch(
    query: string,
    level?: number | null,
    topK = 8
  ): Promise<LibrarySearchResponse> {
    const search = new URLSearchParams();
    search.set('q', query.trim());
    search.set('top_k', String(topK));
    if (level !== undefined && level !== null) {
      search.set('level', String(level));
    }
    const res = await httpClient.get<LibrarySearchResponse>(
      `/api/library/search?${search.toString()}`
    );
    return res.data;
  },
};
