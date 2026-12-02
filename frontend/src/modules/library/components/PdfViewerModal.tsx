import { useEffect } from 'react';
import { Link } from 'react-router-dom';
import {
  X,
  Download,
  ExternalLink,
  FileText,
  Stethoscope,
  GraduationCap,
} from 'lucide-react';
import type { LibraryDocument } from '../types/library';
import { resolveStaticPdfUrl } from '../services/libraryService';

interface PdfViewerModalProps {
  document: LibraryDocument | null;
  initialPage?: number;
  onClose: () => void;
}

export default function PdfViewerModal({
  document: doc,
  initialPage = 1,
  onClose,
}: PdfViewerModalProps) {
  useEffect(() => {
    if (!doc) return;
    const handleKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', handleKey);
    return () => window.removeEventListener('keydown', handleKey);
  }, [doc, onClose]);

  if (!doc) return null;

  const basePdfUrl = resolveStaticPdfUrl(doc.pdf_url);
  const viewerUrl = initialPage > 1 ? `${basePdfUrl}#page=${initialPage}` : basePdfUrl;

  return (
    <div
      className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-2 sm:p-4 lg:p-6"
      role="dialog"
      aria-modal="true"
      aria-labelledby="pdf-modal-title"
      onClick={onClose}
    >
      <div
        className="w-full max-w-[1440px] h-[92vh] bg-white rounded-[28px] shadow-2xl flex flex-col overflow-hidden border border-slate-200/80"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Cabecera del Visor */}
        <div className="px-5 sm:px-7 py-4 border-b border-slate-200/80 flex flex-col lg:flex-row lg:items-center justify-between gap-3 bg-white">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2 text-xs text-slate-500 mb-1">
              <GraduationCap className="w-4 h-4 text-blue-600 shrink-0" />
              <span className="font-semibold text-blue-700">
                Nivel {doc.level} ({doc.semester_range})
              </span>
              <span className="text-slate-300">•</span>
              <span>{doc.area}</span>
              <span className="text-slate-300">•</span>
              <span>
                {doc.pages} págs. · {doc.size_mb.toFixed(2)} MB · {doc.year}
              </span>
              {initialPage > 1 && (
                <>
                  <span className="text-slate-300">•</span>
                  <span className="font-mono text-indigo-700 font-medium">
                    Abierto en pág. {initialPage}
                  </span>
                </>
              )}
            </div>
            <h2
              id="pdf-modal-title"
              className="text-base sm:text-lg font-medium text-[#1f1f1f] truncate"
            >
              {doc.title}
            </h2>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <a
              href={basePdfUrl}
              download={doc.filename}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full text-xs font-medium text-slate-700 bg-white border border-slate-200 hover:border-blue-300 hover:text-blue-700 transition-colors"
            >
              <Download className="w-3.5 h-3.5" />
              <span>Descargar PDF</span>
            </a>
            <a
              href={viewerUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full text-xs font-medium text-white bg-gradient-to-r from-cyan-600 via-blue-600 to-indigo-600 hover:from-cyan-700 hover:via-blue-700 hover:to-indigo-700 transition-all shadow-xs"
            >
              <ExternalLink className="w-3.5 h-3.5" />
              <span>Nueva pestaña</span>
            </a>
            <button
              type="button"
              onClick={onClose}
              aria-label="Cerrar visor de documento"
              className="p-2 rounded-full text-slate-500 hover:text-slate-900 hover:bg-slate-100 transition-colors cursor-pointer"
            >
              <X className="w-5 h-5" />
            </button>
          </div>
        </div>

        {/* Barra de Casos Clínicos Relacionados (si aplica) */}
        {doc.related_cases.length > 0 && (
          <div className="px-5 sm:px-7 py-2.5 bg-slate-50/90 border-b border-slate-200/70 flex flex-wrap items-center gap-3 text-xs">
            <div className="flex items-center gap-1.5 text-slate-600 font-medium">
              <Stethoscope className="w-4 h-4 text-cyan-600" />
              <span>Practicar casos simulados basados en esta guía:</span>
            </div>
            <div className="flex flex-wrap items-center gap-3">
              {doc.related_cases.map((rc) => (
                <Link
                  key={rc.id}
                  to={`/cases/${rc.id}`}
                  onClick={onClose}
                  className="text-blue-700 hover:text-indigo-700 font-medium underline underline-offset-2"
                >
                  {rc.titulo}
                </Link>
              ))}
            </div>
          </div>
        )}

        {/* Visor Nativo de PDF */}
        <div className="flex-1 bg-slate-100 relative min-h-0">
          {doc.available_on_disk ? (
            <iframe
              key={viewerUrl}
              src={viewerUrl}
              title={doc.title}
              className="w-full h-full border-0"
            />
          ) : (
            <div className="h-full flex flex-col items-center justify-center p-8 text-center text-slate-500">
              <FileText className="w-10 h-10 text-slate-400 mb-3" />
              <p className="text-sm font-medium text-slate-700">
                Archivo PDF no disponible temporalmente en el almacenamiento local.
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
