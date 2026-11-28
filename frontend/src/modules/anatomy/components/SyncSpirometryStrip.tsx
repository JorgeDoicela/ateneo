import React, { useEffect, useRef } from 'react';

interface SyncSpirometryStripProps {
  respiratoryRate: number;
  isPlaying: boolean;
  pattern: 'normal' | 'restrictive' | 'obstructive' | 'collapse';
  spo2: number;
}

/**
 * Curva fisiológica de volumen pulmonar (espirograma tiempo-volumen) en fase [0, 1):
 * - normal: inspiración 0..0.40, espiración elástica 0.40..0.85
 * - obstructive (EPOC): espiración prolongada cóncava por atrapamiento aéreo
 * - restrictive (NAC/TB): amplitud reducida con taquipnea
 * - collapse (Neumotórax): amplitud severamente reducida con taquipnea compensadora
 */
function sampleVentilationWave(
  phase: number,
  pattern: 'normal' | 'restrictive' | 'obstructive' | 'collapse'
): number {
  const amp =
    pattern === 'collapse'
      ? 0.42
      : pattern === 'restrictive'
        ? 0.62
        : pattern === 'obstructive'
          ? 0.78
          : 0.92;

  const inspEnd = pattern === 'obstructive' ? 0.30 : 0.40;
  if (phase < inspEnd) {
    const u = phase / inspEnd;
    return Math.sin(u * (Math.PI / 2)) * amp;
  }

  const expDuration = pattern === 'obstructive' ? 0.66 : 0.48;
  const uExp = Math.min(1, (phase - inspEnd) / expDuration);
  if (pattern === 'obstructive') {
    // Descenso exponencial lento característico del atrapamiento aéreo en EPOC
    return amp * Math.pow(1 - uExp, 2.2);
  }
  return amp * Math.cos(uExp * (Math.PI / 2));
}

const PATTERN_LABELS: Record<'normal' | 'restrictive' | 'obstructive' | 'collapse', string> = {
  normal: 'Sinusal Vent.',
  restrictive: 'Restrictivo',
  obstructive: 'Obstructivo',
  collapse: 'Colapso Der.',
};

export const SyncSpirometryStrip: React.FC<SyncSpirometryStripProps> = ({
  respiratoryRate,
  isPlaying,
  pattern,
  spo2,
}) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const phaseRef = useRef<number>(0);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    let animId = 0;
    let lastTime = performance.now();

    const draw = (now: number) => {
      const dt = Math.min(0.05, (now - lastTime) / 1000);
      lastTime = now;

      if (isPlaying) {
        phaseRef.current = (phaseRef.current + dt * (respiratoryRate / 60)) % 1;
      }

      const w = canvas.width;
      const h = canvas.height;
      ctx.clearRect(0, 0, w, h);

      // Fondo clínico claro estilo Ateneo+ (sin bloques negros)
      ctx.fillStyle = '#f8fafc';
      ctx.fillRect(0, 0, w, h);

      ctx.strokeStyle = 'rgba(37, 99, 235, 0.08)';
      ctx.lineWidth = 1;
      for (let x = 0; x < w; x += 16) {
        ctx.beginPath();
        ctx.moveTo(x, 0);
        ctx.lineTo(x, h);
        ctx.stroke();
      }
      for (let y = 0; y < h; y += 16) {
        ctx.beginPath();
        ctx.moveTo(0, y);
        ctx.lineTo(w, y);
        ctx.stroke();
      }

      const baseline = h * 0.82;
      const maxH = h * 0.68;
      const cyclesVisible = 2.2;

      const strokeColor =
        pattern === 'collapse'
          ? '#dc2626'
          : pattern === 'obstructive' || pattern === 'restrictive'
            ? '#d97706'
            : '#0284c7';

      ctx.strokeStyle = strokeColor;
      ctx.lineWidth = 2.1;
      ctx.beginPath();

      for (let px = 0; px < w; px++) {
        const tNorm = px / w;
        const p = (tNorm * cyclesVisible - phaseRef.current + 10) % 1;
        const val = sampleVentilationWave(p, pattern);
        const py = baseline - val * maxH;
        if (px === 0) ctx.moveTo(px, py);
        else ctx.lineTo(px, py);
      }
      ctx.stroke();

      animId = requestAnimationFrame(draw);
    };

    animId = requestAnimationFrame(draw);
    return () => cancelAnimationFrame(animId);
  }, [respiratoryRate, isPlaying, pattern]);

  const spo2Color =
    spo2 < 90 ? 'text-red-600' : spo2 < 95 ? 'text-amber-600' : 'text-cyan-600';

  return (
    <div className="bg-white/90 backdrop-blur-xl rounded-[20px] border border-white/90 px-3.5 py-2 shadow-md flex items-center gap-3">
      <div className="flex flex-col leading-tight min-w-[78px]">
        <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">
          Ventilación
        </span>
        <div className="flex items-baseline gap-1.5">
          <span className="text-base font-mono font-bold text-[#0b57d0]">
            {respiratoryRate}
          </span>
          <span className="text-[10px] text-slate-500 font-medium">rpm</span>
          <span className={`text-xs font-mono font-bold ${spo2Color}`}>{spo2}%</span>
        </div>
        <span className="text-[9px] font-semibold text-slate-600 uppercase tracking-tight">
          {PATTERN_LABELS[pattern]}
        </span>
      </div>
      <canvas
        ref={canvasRef}
        width={185}
        height={48}
        className="rounded-xl border border-slate-200/80 block"
        aria-label="Monitor de curva ventilatoria sincronizada"
      />
    </div>
  );
};

export default SyncSpirometryStrip;
