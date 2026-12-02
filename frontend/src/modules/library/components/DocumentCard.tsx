import { Link } from 'react-router-dom';
import {
  FileText,
  Download,
  BookOpen,
  Sparkles,
  Stethoscope,
  GraduationCap,
} from 'lucide-react';
import type { LibraryDocument } from '../types/library';
import { resolveStaticPdfUrl } from '../services/libraryService';

interface DocumentCardProps {
  document: LibraryDocument;
  onOpenPdf: (doc: LibraryDocument, page?: number) => void;
}

const LEVEL_ACCENT_TEXT: Record<number, string> = {
  1: 'text-cyan-700',
  2: 'text-blue-700',
  3: 'text-indigo-700',
  4: 'text-violet-700',
};

export default function DocumentCard({ document: doc, onOpenPdf }: DocumentCardProps) {
  const levelColor = LEVEL_ACCENT_TEXT[doc.level] ?? 'text-blue-700';
  const pdfHref = resolveStaticPdfUrl(doc.pdf_url);

  return (
    <article className="bg-white rounded-[28px] p-6 border border-slate-200/50 hover:border-blue-300/80 hover:shadow-md hover:shadow-indigo-500/5 transition-all flex flex-col justify-between gap-4">
      <div className="space-y-3">
        {/* Meta superior plana sin cajas decorativas */}
        <div className="flex items-center justify-between gap-2 text-xs">
          <div className="flex items-center gap-1.5 min-w-0">
            <GraduationCap className={`w-4 h-4 shrink-0 ${levelColor}`} />
            <span className={`font-semibold truncate ${levelColor}`}>
              Nivel {doc.level} · {doc.semester_range}
            </span>
          </div>
          <span className="text-slate-400 font-mono shrink-0">{doc.year}</span>
        </div>

        {/* Área y estado de indexación RAG */}
        <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-slate-500">
          <span className="font-medium text-slate-700">{doc.area}</span>
          <span className="text-slate-300">•</span>
          <span>{doc.pages} págs.</span>
          <span className="text-slate-300">•</span>
          <span>{doc.size_mb.toFixed(1)} MB</span>
          {doc.rag_indexed && (
            <>
              <span className="text-slate-300">•</span>
              <span className="inline-flex items-center gap-1 text-indigo-600 font-medium">
                <Sparkles className="w-3.5 h-3.5" />
                RAG IA v3
              </span>
            </>
          )}
        </div>

        {/* Título y descripción */}
        <div>
          <h3 className="text-base font-medium text-[#1f1f1f] leading-snug mb-1.5">
            {doc.title}
          </h3>
          <p className="text-sm text-[#444746] leading-relaxed line-clamp-3">
            {doc.subtitle}
          </p>
        </div>

        {/* Códigos CIE-10 y competencias clave en texto tipográfico limpio */}
        {(doc.cie10_codes.length > 0 || doc.competencies.length > 0) && (
          <div className="pt-1 space-y-1 text-xs text-slate-500">
            {doc.cie10_codes.length > 0 && (
              <div className="font-mono text-[11px] text-slate-500">
                CIE-10: {doc.cie10_codes.join(' · ')}
              </div>
            )}
            {doc.competencies.length > 0 && (
              <div className="text-[11px] text-slate-500 line-clamp-2">
                {doc.competencies.join(' • ')}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Pie de tarjeta: casos vinculados + acciones */}
      <div className="pt-3 border-t border-slate-100 space-y-3">
        {doc.related_cases.length > 0 && (
          <div className="flex items-start gap-1.5 text-xs">
            <Stethoscope className="w-3.5 h-3.5 text-cyan-600 shrink-0 mt-0.5" />
            <div className="flex flex-wrap gap-x-2 gap-y-1">
              {doc.related_cases.slice(0, 2).map((rc) => (
                <Link
                  key={rc.id}
                  to={`/cases/${rc.id}`}
                  className="text-blue-700 hover:text-indigo-700 font-medium underline underline-offset-2 line-clamp-1"
                >
                  Practicar: {rc.titulo}
                </Link>
              ))}
            </div>
          </div>
        )}

        <div className="flex items-center justify-between gap-2">
          <button
            type="button"
            disabled={!doc.available_on_disk}
            onClick={() => onOpenPdf(doc, 1)}
            className="flex-1 py-2 px-4 bg-gradient-to-r from-cyan-600 via-blue-600 to-indigo-600 hover:from-cyan-700 hover:via-blue-700 hover:to-indigo-700 disabled:opacity-50 text-white text-xs font-medium rounded-full transition-all shadow-xs flex items-center justify-center gap-1.5 cursor-pointer"
          >
            <BookOpen className="w-3.5 h-3.5" />
            <span>Leer PDF Oficial</span>
          </button>

          <a
            href={pdfHref}
            download={doc.filename}
            title={`Descargar ${doc.filename}`}
            className="p-2 rounded-full text-slate-600 hover:text-blue-700 bg-white border border-slate-200 hover:border-blue-300 transition-colors shrink-0"
          >
            <Download className="w-4 h-4" />
          </a>

          <a
            href={pdfHref}
            target="_blank"
            rel="noopener noreferrer"
            title="Abrir PDF en nueva pestaña"
            className="p-2 rounded-full text-slate-600 hover:text-blue-700 bg-white border border-slate-200 hover:border-blue-300 transition-colors shrink-0"
          >
            <FileText className="w-4 h-4" />
          </a>
        </div>
      </div>
    </article>
  );
}
