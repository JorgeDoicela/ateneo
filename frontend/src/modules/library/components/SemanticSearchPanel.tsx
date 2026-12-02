import { Sparkles, BookOpen, ExternalLink, FileSearch } from 'lucide-react';
import type { LibraryDocument, LibrarySearchResponse, LibrarySemanticHit } from '../types/library';
import { resolveStaticPdfUrl } from '../services/libraryService';

interface SemanticSearchPanelProps {
  result: LibrarySearchResponse | null;
  isLoading: boolean;
  error: string | null;
  documentsById: Record<string, LibraryDocument>;
  onOpenDocument: (doc: LibraryDocument, page?: number) => void;
  onClear: () => void;
}

export default function SemanticSearchPanel({
  result,
  isLoading,
  error,
  documentsById,
  onOpenDocument,
  onClear,
}: SemanticSearchPanelProps) {
  if (isLoading) {
    return (
      <section className="bg-white/90 backdrop-blur-xl rounded-[28px] p-6 border border-slate-200/70 space-y-3">
        <div className="flex items-center gap-2 text-sm text-indigo-700 font-medium">
          <Sparkles className="w-4 h-4 animate-pulse" />
          <span>Buscando en 6,895 fragmentos normativos con Ateneo-BGE-M3 v3 + BM25 + RRF...</span>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {[1, 2].map((i) => (
            <div key={i} className="h-28 rounded-2xl bg-slate-100 animate-pulse" />
          ))}
        </div>
      </section>
    );
  }

  if (error) {
    return (
      <section className="bg-white rounded-[28px] p-6 border border-red-200 text-sm text-red-700 flex items-center justify-between gap-4">
        <span>{error}</span>
        <button
          type="button"
          onClick={onClear}
          className="text-xs font-medium underline cursor-pointer shrink-0"
        >
          Cerrar
        </button>
      </section>
    );
  }

  if (!result) return null;

  const handleOpenHit = (hit: LibrarySemanticHit) => {
    if (hit.document_id && documentsById[hit.document_id]) {
      onOpenDocument(documentsById[hit.document_id], hit.page);
    }
  };

  return (
    <section className="bg-white/95 backdrop-blur-xl rounded-[28px] p-6 border border-indigo-200/70 shadow-sm space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-3 border-b border-slate-100">
        <div className="flex items-center gap-2 text-sm">
          <Sparkles className="w-4 h-4 text-indigo-600 shrink-0" />
          <span className="font-semibold text-[#1f1f1f]">
            Resultados de Búsqueda Semántica IA ({result.total_hits})
          </span>
          <span className="text-slate-300 hidden sm:inline">•</span>
          <span className="text-xs text-slate-500 font-mono hidden sm:inline">
            {result.engine}
          </span>
        </div>
        <button
          type="button"
          onClick={onClear}
          className="text-xs font-medium text-slate-500 hover:text-slate-900 underline underline-offset-2 self-start sm:self-auto cursor-pointer"
        >
          Limpiar resultados IA
        </button>
      </div>

      {result.hits.length === 0 ? (
        <div className="py-6 flex flex-col items-center text-center text-slate-500 text-sm">
          <FileSearch className="w-7 h-7 text-slate-400 mb-2" />
          <p>No se encontraron fragmentos normativos para esta consulta en el nivel seleccionado.</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {result.hits.map((hit) => {
            const matchedDoc = hit.document_id ? documentsById[hit.document_id] : undefined;
            const externalUrl = hit.pdf_page_url ? resolveStaticPdfUrl(hit.pdf_page_url) : null;

            return (
              <div
                key={hit.chunk_id}
                className="p-4 rounded-2xl border border-slate-200/70 hover:border-indigo-300/80 bg-slate-50/50 flex flex-col justify-between gap-3 transition-colors"
              >
                <div className="space-y-1.5">
                  <div className="flex items-center justify-between gap-2 text-xs">
                    <span className="font-semibold text-indigo-700 truncate">
                      {hit.document_title}
                    </span>
                    <span className="font-mono text-[11px] text-slate-500 shrink-0">
                      Pág. {hit.page}
                    </span>
                  </div>
                  {(hit.semester_range || hit.area) && (
                    <div className="text-[11px] text-slate-500 flex items-center gap-1.5">
                      {hit.semester_range && <span>{hit.semester_range}</span>}
                      {hit.semester_range && hit.area && <span className="text-slate-300">•</span>}
                      {hit.area && <span>{hit.area}</span>}
                    </div>
                  )}
                  <p className="text-xs text-[#444746] leading-relaxed line-clamp-4">
                    “{hit.snippet}”
                  </p>
                </div>

                <div className="flex items-center justify-between gap-2 pt-2 border-t border-slate-200/60">
                  <span className="font-mono text-[11px] text-slate-400">
                    RRF {hit.score.toFixed(4)}
                  </span>
                  <div className="flex items-center gap-3">
                    {matchedDoc && (
                      <button
                        type="button"
                        onClick={() => handleOpenHit(hit)}
                        className="inline-flex items-center gap-1 text-xs font-medium text-blue-700 hover:text-indigo-700 cursor-pointer"
                      >
                        <BookOpen className="w-3.5 h-3.5" />
                        <span>Abrir en pág. {hit.page}</span>
                      </button>
                    )}
                    {externalUrl && (
                      <a
                        href={externalUrl}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1 text-xs text-slate-500 hover:text-slate-800"
                      >
                        <ExternalLink className="w-3.5 h-3.5" />
                        <span>PDF</span>
                      </a>
                    )}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}
