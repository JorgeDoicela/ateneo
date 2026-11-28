import React, { useEffect, useRef } from 'react';

interface SyncEcgStripProps {
  bpm: number;
  isPlaying: boolean;
  stElevation: boolean;
}

/**
 * Evaluador fisiológico de señal ECG derivación DII en fase [0, 1).
 * Onda P (0.10-0.22), Complejo QRS (0.28-0.38), Segmento ST (0.38-0.52), Onda T (0.52-0.72).
 */
function sampleEcgWave(phase: number, stElevation: boolean): number {
  let y = 0;
  // Onda P
  if (phase >= 0.10 && phase <= 0.22) {
    const u = (phase - 0.10) / 0.12;
    y += Math.sin(u * Math.PI) * 0.16;
  }
  // Onda Q
  if (phase >= 0.27 && phase < 0.30) {
    const u = (phase - 0.27) / 0.03;
    y -= Math.sin(u * Math.PI) * 0.18;
  }
  // Onda R
  if (phase >= 0.30 && phase < 0.34) {
    const u = (phase - 0.30) / 0.04;
    y += Math.sin(u * Math.PI) * 0.96;
  }
  // Onda S
  if (phase >= 0.34 && phase < 0.38) {
    const u = (phase - 0.34) / 0.04;
    y -= Math.sin(u * Math.PI) * 0.26;
  }
  // Elevación del segmento ST en IAM anterior
  if (stElevation && phase >= 0.37 && phase <= 0.56) {
    const u = (phase - 0.37) / 0.19;
    y += Math.sin(u * Math.PI * 0.85) * 0.34;
  }
  // Onda T
  if (phase >= 0.50 && phase <= 0.72) {
    const u = (phase - 0.50) / 0.22;
    y += Math.sin(u * Math.PI) * (stElevation ? 0.38 : 0.28);
  }
  return y;
}

export const SyncEcgStrip: React.FC<SyncEcgStripProps> = ({
  bpm,
  isPlaying,
  stElevation,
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
        const beatsPerSec = bpm / 60;
        phaseRef.current = (phaseRef.current + dt * beatsPerSec) % 1;
      }

      const w = canvas.width;
      const h = canvas.height;
      ctx.clearRect(0, 0, w, h);

      // Fondo clínico claro estilo Ateneo+ (sin bloques negros)
      ctx.fillStyle = '#f8fafc';
      ctx.fillRect(0, 0, w, h);

      // Cuadrícula milimétrica clínica sutil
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

      // Trazado continuo desplazándose en sincronía con la fase cardíaca
      const baseline = h * 0.64;
      const amp = h * 0.44;
      const cyclesVisible = 2.4;

      ctx.strokeStyle = stElevation ? '#d97706' : '#059669';
      ctx.lineWidth = 2.1;
      ctx.beginPath();

      for (let px = 0; px < w; px++) {
        const tNorm = px / w;
        const p = (tNorm * cyclesVisible - phaseRef.current + 10) % 1;
        const val = sampleEcgWave(p, stElevation);
        const py = baseline - val * amp;
        if (px === 0) ctx.moveTo(px, py);
        else ctx.lineTo(px, py);
      }
      ctx.stroke();

      animId = requestAnimationFrame(draw);
    };

    animId = requestAnimationFrame(draw);
    return () => cancelAnimationFrame(animId);
  }, [bpm, isPlaying, stElevation]);

  return (
    <div className="bg-white/90 backdrop-blur-xl rounded-[20px] border border-white/90 px-3.5 py-2 shadow-md flex items-center gap-3">
      <div className="flex flex-col leading-tight min-w-[66px]">
        <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">
          ECG DII
        </span>
        <div className="flex items-baseline gap-1">
          <span
            className={`text-lg font-mono font-bold ${
              stElevation ? 'text-amber-600' : 'text-emerald-600'
            }`}
          >
            {bpm}
          </span>
          <span className="text-[10px] text-slate-500 font-medium">BPM</span>
        </div>
        {stElevation && (
          <span className="text-[9px] font-semibold text-amber-600 uppercase tracking-tight">
            Supra ST
          </span>
        )}
      </div>
      <canvas
        ref={canvasRef}
        width={190}
        height={48}
        className="rounded-xl border border-slate-200/80 block"
        aria-label="Monitor de electrocardiograma sincronizado"
      />
    </div>
  );
};

export default SyncEcgStrip;
