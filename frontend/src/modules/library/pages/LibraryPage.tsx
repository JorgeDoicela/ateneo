import { FormEvent, useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  BookOpen,
  Search,
  Sparkles,
  GraduationCap,
  Layers,
  Filter,
  AlertCircle,
} from 'lucide-react';
import { libraryService } from '../services/libraryService';
import type { LibraryDocument, LibrarySearchResponse } from '../types/library';
import DocumentCard from '../components/DocumentCard';
import PdfViewerModal from '../components/PdfViewerModal';
import SemanticSearchPanel from '../components/SemanticSearchPanel';

export default function LibraryPage() {
  const [selectedLevel, setSelectedLevel] = useState<number | null>(null);
  const [selectedArea, setSelectedArea] = useState<string>('');
  const [searchInput, setSearchInput] = useState<string>('');
  const [ragOnly, setRagOnly] = useState<boolean>(false);

  // Estado del visor PDF integrado
  const [activePdf, setActivePdf] = useState<{ doc: LibraryDocument; page: number } | null>(null);

  // Estado de búsqueda semántica IA (Ateneo-BGE-M3 v3)
  const [semanticResult, setSemanticResult] = useState<LibrarySearchResponse | null>(null);
  const [semanticLoading, setSemanticLoading] = useState<boolean>(false);
  const [semanticError, setSemanticError] = useState<string | null>(null);

  // Catálogo maestro completo (cacheado por React Query) para lookup instantáneo de hits RAG
  const {
    data: masterCatalog,
    isLoading,
    isError,
    refetch,
  } = useQuery({
    queryKey: ['library', 'catalog', 'all'],
    queryFn: () => libraryService.getDocuments(),
    staleTime: 5 * 60 * 1000,
  });

  const documentsById = useMemo(() => {
    const map: Record<string, LibraryDocument> = {};
    for (const d of masterCatalog?.documents ?? []) {
      map[d.id] = d;
    }
    return map;
  }, [masterCatalog]);

  const filteredDocuments = useMemo(() => {
    const docs = masterCatalog?.documents ?? [];
    const qNorm = searchInput
      .normalize('NFKD')
      .replace(/[\u0300-\u036f]/g, '')
      .trim()
      .toLowerCase();
    const tokens = qNorm.split(/\s+/).filter((t) => t.length >= 2);

    return docs.filter((doc) => {
      if (selectedLevel !== null && doc.level !== selectedLevel) return false;
      if (selectedArea && doc.area !== selectedArea) return false;
      if (ragOnly && !doc.rag_indexed) return false;
      if (tokens.length > 0) {
        const hay = [
          doc.title,
          doc.subtitle,
          doc.area,
          doc.level_name,
          doc.semester_range,
          ...doc.cie10_codes,
          ...doc.competencies,
        ]
          .join(' ')
          .normalize('NFKD')
          .replace(/[\u0300-\u036f]/g, '')
          .toLowerCase();
        if (!tokens.every((tok) => hay.includes(tok))) return false;
      }
      return true;
    });
  }, [masterCatalog, selectedLevel, selectedArea, ragOnly, searchInput]);

  const activeLevelInfo = useMemo(
    () => (masterCatalog?.levels ?? []).find((l) => l.level === selectedLevel) ?? null,
    [masterCatalog, selectedLevel]
  );

  const handleSemanticSearch = async (e?: FormEvent) => {
    if (e) e.preventDefault();
    const q = searchInput.trim();
    if (q.length < 3) {
      setSemanticError('Ingresa al menos 3 caracteres para ejecutar la búsqueda semántica IA.');
      return;
    }
    setSemanticLoading(true);
    setSemanticError(null);
    try {
      const res = await libraryService.semanticSearch(q, selectedLevel, 8);
      setSemanticResult(res);
    } catch {
      setSemanticError('No se pudo completar la búsqueda semántica RAG. Intenta nuevamente.');
    } finally {
      setSemanticLoading(false);
    }
  };

  const handleOpenPdf = (doc: LibraryDocument, page = 1) => {
    setActivePdf({ doc, page });
  };

  return (
    <div className="space-y-6">
      {/* Cabecera Institucional */}
      <header className="space-y-2">
        <div className="flex flex-wrap items-center gap-2 text-xs text-slate-500">
          <BookOpen className="w-4 h-4 text-blue-600" />
          <span className="font-semibold uppercase tracking-wide text-blue-700">
            Biblioteca Clínica Oficial de Ecuador
          </span>
          <span className="text-slate-300">•</span>
          <span>Ministerio de Salud Pública (MSP)</span>
          {masterCatalog && (
            <>
              <span className="text-slate-300">•</span>
              <span className="font-mono text-slate-600">
                {masterCatalog.total_documents} documentos · {masterCatalog.total_pages.toLocaleString('es-EC')} páginas
              </span>
            </>
          )}
        </div>

        <h1 className="text-[28px] sm:text-[34px] font-normal text-[#1f1f1f] leading-[1.2] font-heading">
          Guías de Práctica Clínica y Normativa por Nivel Formativo
        </h1>
        <p className="text-sm text-[#444746] max-w-3xl leading-relaxed">
          Repositorio curado de documentos oficiales de medicina del Ecuador estructurado desde el
          Ciclo Básico (1.º semestre) hasta el Internado Rotativo y preparación CACES, con lector PDF
          integrado y búsqueda semántica impulsada por Ateneo-BGE-M3 v3.
        </p>
      </header>

      {/* Pestañas Planas por Nivel Académico (Estándar Ateneo+ Design System) */}
      <nav
        aria-label="Niveles académicos de medicina"
        className="flex items-center gap-5 sm:gap-7 border-b border-slate-200 overflow-x-auto pb-px"
      >
        <button
          type="button"
          onClick={() => {
            setSelectedLevel(null);
            setSelectedArea('');
          }}
          className={`pb-3 text-sm whitespace-nowrap flex items-center gap-1.5 border-b-2 -mb-[1px] transition-colors cursor-pointer ${
            selectedLevel === null
              ? 'border-blue-600 text-blue-700 font-semibold'
              : 'border-transparent text-slate-600 hover:text-slate-900 font-medium'
          }`}
        >
          <Layers className="w-4 h-4" />
          <span>Todos los niveles</span>
          {masterCatalog && (
            <span className="text-xs text-slate-400 font-mono">({masterCatalog.total_documents})</span>
          )}
        </button>

        {(masterCatalog?.levels ?? []).map((lvl) => {
          const isActive = selectedLevel === lvl.level;
          return (
            <button
              key={lvl.level}
              type="button"
              onClick={() => {
                setSelectedLevel(lvl.level);
                setSelectedArea('');
              }}
              className={`pb-3 text-sm whitespace-nowrap flex items-center gap-1.5 border-b-2 -mb-[1px] transition-colors cursor-pointer ${
                isActive
                  ? 'border-cyan-600 text-cyan-700 font-semibold'
                  : 'border-transparent text-slate-600 hover:text-slate-900 font-medium'
              }`}
            >
              <GraduationCap className="w-4 h-4" />
              <span>{lvl.short_label}</span>
              <span className="text-xs text-slate-400 font-mono">({lvl.document_count})</span>
            </button>
          );
        })}
      </nav>

      {/* Descripción del nivel seleccionado */}
      {activeLevelInfo && (
        <div className="bg-white/85 backdrop-blur-md rounded-[22px] px-5 py-4 border border-slate-200/60 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-semibold text-[#1f1f1f]">
              Nivel {activeLevelInfo.level}: {activeLevelInfo.name} ({activeLevelInfo.semester_range})
            </h2>
            <p className="text-xs text-[#444746] mt-0.5 leading-relaxed">
              {activeLevelInfo.description}
            </p>
          </div>
          <div className="text-xs font-mono text-slate-500 shrink-0">
            {activeLevelInfo.document_count} PDFs · {activeLevelInfo.total_pages.toLocaleString('es-EC')} págs.
          </div>
        </div>
      )}

      {/* Barra de Búsqueda Dual (Catálogo + Semántica IA) y Filtro por Área */}
      <form
        onSubmit={handleSemanticSearch}
        className="flex flex-col lg:flex-row items-stretch lg:items-center gap-3"
      >
        <div className="flex-1 flex items-center gap-2.5 px-4 py-2.5 rounded-full bg-white/80 hover:bg-white backdrop-blur-md border border-slate-200/80 focus-within:border-blue-400 focus-within:ring-2 focus-within:ring-blue-500/20 transition-all">
          <Search className="w-4 h-4 text-slate-400 shrink-0" />
          <input
            type="search"
            value={searchInput}
            onChange={(e) => setSearchInput(e.target.value)}
            placeholder="Filtrar por título, CIE-10 (ej. O14, E11) o escribir una consulta clínica para IA..."
            aria-label="Buscar documentos o realizar consulta clínica"
            className="w-full bg-transparent text-sm text-[#1f1f1f] placeholder:text-slate-400 focus:outline-none"
          />
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <div className="flex items-center gap-2 px-3.5 py-2 rounded-full bg-white/80 border border-slate-200/80 text-xs text-slate-700">
            <Filter className="w-3.5 h-3.5 text-slate-500 shrink-0" />
            <select
              aria-label="Filtrar por área médica"
              value={selectedArea}
              onChange={(e) => setSelectedArea(e.target.value)}
              className="bg-transparent text-xs font-medium text-slate-700 focus:outline-none cursor-pointer"
            >
              <option value="">Todas las áreas médicas</option>
              {(masterCatalog?.available_areas ?? []).map((area) => (
                <option key={area} value={area}>
                  {area}
                </option>
              ))}
            </select>
          </div>

          <label className="inline-flex items-center gap-2 px-3.5 py-2 rounded-full bg-white/80 border border-slate-200/80 text-xs text-slate-700 cursor-pointer select-none">
            <input
              type="checkbox"
              checked={ragOnly}
              onChange={(e) => setRagOnly(e.target.checked)}
              className="rounded border-slate-300 text-blue-600 focus:ring-blue-500"
            />
            <span>Solo indexados RAG IA</span>
          </label>

          <button
            type="submit"
            disabled={semanticLoading || searchInput.trim().length < 3}
            className="py-2.5 px-5 bg-gradient-to-r from-cyan-600 via-blue-600 to-indigo-600 hover:from-cyan-700 hover:via-blue-700 hover:to-indigo-700 disabled:opacity-50 text-white font-medium text-xs rounded-full transition-all shadow-sm flex items-center justify-center gap-1.5 cursor-pointer"
          >
            <Sparkles className="w-3.5 h-3.5" />
            <span>Buscar en textos con IA</span>
          </button>
        </div>
      </form>

      {/* Panel de Búsqueda Semántica IA */}
      <SemanticSearchPanel
        result={semanticResult}
        isLoading={semanticLoading}
        error={semanticError}
        documentsById={documentsById}
        onOpenDocument={handleOpenPdf}
        onClear={() => {
          setSemanticResult(null);
          setSemanticError(null);
        }}
      />

      {/* Estados del Catálogo Principal */}
      {isLoading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-6">
          {[1, 2, 3, 4, 5, 6].map((i) => (
            <div key={i} className="h-64 bg-white rounded-[28px] p-6 animate-pulse border border-slate-200/50" />
          ))}
        </div>
      ) : isError ? (
        <div className="bg-white rounded-[28px] p-8 text-center space-y-3 border border-red-200">
          <AlertCircle className="w-8 h-8 text-red-500 mx-auto" />
          <p className="text-sm text-slate-700 font-medium">
            No se pudo cargar el catálogo de la Biblioteca Clínica Oficial.
          </p>
          <button
            type="button"
            onClick={() => refetch()}
            className="px-5 py-2 rounded-full text-xs font-medium text-white bg-blue-600 hover:bg-blue-700 cursor-pointer"
          >
            Reintentar
          </button>
        </div>
      ) : filteredDocuments.length === 0 ? (
        <div className="bg-white rounded-[28px] p-10 text-center space-y-2 border border-slate-200/60">
          <BookOpen className="w-8 h-8 text-slate-400 mx-auto" />
          <p className="text-sm font-medium text-slate-700">
            No se encontraron documentos para los filtros aplicados.
          </p>
          <p className="text-xs text-slate-500">
            Prueba limpiar los filtros o utiliza el botón «Buscar en textos con IA» para consultar
            dentro del contenido completo de las guías.
          </p>
        </div>
      ) : (
        <section aria-label="Listado de documentos oficiales" className="space-y-3">
          <div className="text-xs text-slate-500 flex items-center justify-between">
            <span>
              Mostrando <strong className="text-slate-800">{filteredDocuments.length}</strong> documentos oficiales
            </span>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-6">
            {filteredDocuments.map((doc) => (
              <DocumentCard key={doc.id} document={doc} onOpenPdf={handleOpenPdf} />
            ))}
          </div>
        </section>
      )}

      {/* Visor PDF Integrado */}
      <PdfViewerModal
        document={activePdf?.doc ?? null}
        initialPage={activePdf?.page ?? 1}
        onClose={() => setActivePdf(null)}
      />
    </div>
  );
}
