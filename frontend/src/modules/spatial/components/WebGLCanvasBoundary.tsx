import { Component, ErrorInfo, ReactNode } from 'react';
import { ArrowLeft, MonitorOff, RotateCcw } from 'lucide-react';

interface WebGLCanvasBoundaryProps {
  children: ReactNode;
  onBackToCatalog: () => void;
}

interface WebGLCanvasBoundaryState {
  hasError: boolean;
  webglSupported: boolean;
  errorMessage: string | null;
}

/**
 * Verifica si el navegador puede inicializar un contexto WebGL2 o WebGL1.
 */
function detectWebGLSupport(): boolean {
  if (typeof window === 'undefined' || typeof document === 'undefined') {
    return false;
  }

  try {
    const canvas = document.createElement('canvas');
    const gl =
      canvas.getContext('webgl2', { failIfMajorPerformanceCaveat: false }) ||
      canvas.getContext('webgl', { failIfMajorPerformanceCaveat: false }) ||
      canvas.getContext('experimental-webgl');

    if (!gl) {
      return false;
    }

    const loseContext = (gl as WebGLRenderingContext).getExtension('WEBGL_lose_context');
    if (loseContext) {
      loseContext.loseContext();
    }

    return true;
  } catch {
    return false;
  }
}

/**
 * Error Boundary y detector de soporte WebGL para vistas 3D de Three.js / R3F.
 * Evita pantallas en blanco cuando la aceleracion grafica esta deshabilitada.
 */
export class WebGLCanvasBoundary extends Component<
  WebGLCanvasBoundaryProps,
  WebGLCanvasBoundaryState
> {
  constructor(props: WebGLCanvasBoundaryProps) {
    super(props);
    const webglSupported = detectWebGLSupport();
    this.state = {
      hasError: !webglSupported,
      webglSupported,
      errorMessage: webglSupported
        ? null
        : 'El navegador no pudo inicializar un contexto gráfico WebGL.',
    };
  }

  static getDerivedStateFromError(error: Error): Partial<WebGLCanvasBoundaryState> {
    return {
      hasError: true,
      errorMessage: error.message || 'Error al inicializar el motor gráfico 3D.',
    };
  }

  componentDidCatch(error: Error, info: ErrorInfo): void {
    console.error('WebGLCanvasBoundary capturó un error de renderizado 3D:', error, info);
  }

  private handleRetry = (): void => {
    const webglSupported = detectWebGLSupport();
    this.setState({
      hasError: !webglSupported,
      webglSupported,
      errorMessage: webglSupported
        ? null
        : 'El navegador sigue sin disponer de contexto WebGL activo.',
    });
  };

  render(): ReactNode {
    if (!this.state.hasError) {
      return this.props.children;
    }

    return (
      <div
        role="alert"
        className="relative z-30 w-full h-full min-h-[420px] flex items-center justify-center p-4 sm:p-6 bg-[#f0f4f9]"
      >
        <div className="w-full max-w-lg bg-white rounded-[28px] p-8 sm:p-10 shadow-sm border border-slate-200/60 text-center">
          <MonitorOff
            className="w-10 h-10 text-blue-600 mx-auto mb-4"
            aria-hidden="true"
          />
          <h2 className="font-heading text-xl sm:text-2xl font-normal text-[#1f1f1f] mb-2">
            Entorno 3D no disponible en este navegador
          </h2>
          <p className="text-sm text-[#444746] leading-relaxed mb-4">
            El simulador espacial requiere aceleración gráfica <strong>WebGL</strong> activa.
            Activa la aceleración por hardware en la configuración de tu navegador o utiliza
            el catálogo clínico estándar.
          </p>
          {this.state.errorMessage && (
            <p className="text-xs font-mono text-slate-500 mb-6 break-words">
              {this.state.errorMessage}
            </p>
          )}
          <div className="flex flex-col sm:flex-row items-center justify-center gap-3">
            <button
              type="button"
              onClick={this.props.onBackToCatalog}
              className="w-full sm:w-auto min-h-[44px] py-2.5 px-7 bg-gradient-to-r from-cyan-600 via-blue-600 to-indigo-600 hover:from-cyan-700 hover:via-blue-700 hover:to-indigo-700 text-white font-medium text-sm rounded-full transition-all shadow-md shadow-blue-500/20 hover:shadow-lg hover:shadow-blue-500/30 active:scale-[0.99] flex items-center justify-center gap-2 cursor-pointer"
            >
              <ArrowLeft className="w-4 h-4" />
              <span>Volver al Catálogo</span>
            </button>
            <button
              type="button"
              onClick={this.handleRetry}
              className="w-full sm:w-auto min-h-[44px] py-2.5 px-6 bg-white hover:bg-slate-50 text-[#1f1f1f] font-medium text-sm rounded-full border border-slate-300 transition-all flex items-center justify-center gap-2 cursor-pointer"
            >
              <RotateCcw className="w-4 h-4 text-[#0b57d0]" />
              <span>Reintentar</span>
            </button>
          </div>
        </div>
      </div>
    );
  }
}

export default WebGLCanvasBoundary;
