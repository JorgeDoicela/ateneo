import type { AuscultationSoundType } from '../types/anatomy';

/**
 * Motor determinístico de auscultación pulmonar clínica en Web Audio API (0 tokens IA, sin assets externos).
 * Sintetiza murmullo vesicular fisiológico, crepitantes teleinspiratorios (NAC/TB),
 * sibilancias espiratorias polifónicas (EPOC) y atenuación unilateral (neumotórax).
 */
export class AuscultationAudioEngine {
  private ctx: AudioContext | null = null;
  private isRunning = false;
  private loopTimer: number | null = null;
  private currentSound: AuscultationSoundType = 'vesicular';
  private currentRr = 16;

  public start(sound: AuscultationSoundType, rr: number): void {
    this.currentSound = sound;
    this.currentRr = rr;
    if (this.isRunning) return;

    const AudioCtx =
      window.AudioContext ||
      (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
    if (!AudioCtx) return;

    this.ctx = new AudioCtx();
    this.isRunning = true;
    this.scheduleBreathCycle();
  }

  public update(sound: AuscultationSoundType, rr: number): void {
    this.currentSound = sound;
    this.currentRr = rr;
  }

  public stop(): void {
    this.isRunning = false;
    if (this.loopTimer !== null) {
      window.clearTimeout(this.loopTimer);
      this.loopTimer = null;
    }
    if (this.ctx) {
      void this.ctx.close().catch(() => undefined);
      this.ctx = null;
    }
  }

  private createNoiseBuffer(ctx: AudioContext, durationSec: number): AudioBuffer {
    const sampleRate = ctx.sampleRate;
    const length = Math.max(1, Math.floor(sampleRate * durationSec));
    const buffer = ctx.createBuffer(1, length, sampleRate);
    const data = buffer.getChannelData(0);
    let lastOut = 0;
    for (let i = 0; i < length; i++) {
      const white = Math.random() * 2 - 1;
      // Ruido rosa/marrón suavizado que imita flujo turbulento aéreo broncoalveolar
      lastOut = (lastOut + 0.06 * white) / 1.06;
      data[i] = lastOut * 2.4;
    }
    return buffer;
  }

  private scheduleBreathCycle(): void {
    if (!this.isRunning || !this.ctx) return;
    const ctx = this.ctx;
    const now = ctx.currentTime;
    const cycleSec = 60 / Math.max(8, Math.min(36, this.currentRr));
    const inspRatio = this.currentSound === 'wheeze' ? 0.32 : 0.42;
    const inspDur = cycleSec * inspRatio;
    const expDur = cycleSec * (1 - inspRatio) * 0.88;

    // 1. Base vesicular (muy atenuada en neumotórax)
    const baseGainPeak = this.currentSound === 'diminished' ? 0.015 : 0.14;
    const noiseSrc = ctx.createBufferSource();
    noiseSrc.buffer = this.createNoiseBuffer(ctx, inspDur + expDur);

    const filter = ctx.createBiquadFilter();
    filter.type = 'bandpass';
    filter.frequency.setValueAtTime(this.currentSound === 'wheeze' ? 420 : 280, now);
    filter.Q.setValueAtTime(1.4, now);

    const gain = ctx.createGain();
    gain.gain.setValueAtTime(0.001, now);
    gain.gain.linearRampToValueAtTime(baseGainPeak, now + inspDur * 0.65);
    gain.gain.linearRampToValueAtTime(baseGainPeak * 0.25, now + inspDur);
    gain.gain.linearRampToValueAtTime(baseGainPeak * 0.55, now + inspDur + expDur * 0.35);
    gain.gain.exponentialRampToValueAtTime(0.001, now + inspDur + expDur);

    noiseSrc.connect(filter);
    filter.connect(gain);
    gain.connect(ctx.destination);
    noiseSrc.start(now);
    noiseSrc.stop(now + inspDur + expDur);

    // 2. Crepitantes teleinspiratorios (NAC / TB)
    if (this.currentSound === 'crackles') {
      const crackleCount = 6;
      for (let i = 0; i < crackleCount; i++) {
        const t = now + inspDur * (0.55 + (i / crackleCount) * 0.42);
        const osc = ctx.createOscillator();
        const cg = ctx.createGain();
        osc.type = 'triangle';
        osc.frequency.setValueAtTime(950 + Math.random() * 650, t);
        cg.gain.setValueAtTime(0.001, t);
        cg.gain.linearRampToValueAtTime(0.08, t + 0.004);
        cg.gain.exponentialRampToValueAtTime(0.001, t + 0.022);
        osc.connect(cg);
        cg.connect(ctx.destination);
        osc.start(t);
        osc.stop(t + 0.026);
      }
    }

    // 3. Sibilancias espiratorias musicales (EPOC / broncoconstricción)
    if (this.currentSound === 'wheeze') {
      const expStart = now + inspDur + 0.04;
      for (const freq of [460, 610]) {
        const osc = ctx.createOscillator();
        const wg = ctx.createGain();
        osc.type = 'sine';
        osc.frequency.setValueAtTime(freq, expStart);
        osc.frequency.linearRampToValueAtTime(freq * 0.88, expStart + expDur * 0.85);
        wg.gain.setValueAtTime(0.001, expStart);
        wg.gain.linearRampToValueAtTime(0.032, expStart + expDur * 0.25);
        wg.gain.exponentialRampToValueAtTime(0.001, expStart + expDur * 0.9);
        osc.connect(wg);
        wg.connect(ctx.destination);
        osc.start(expStart);
        osc.stop(expStart + expDur * 0.92);
      }
    }

    this.loopTimer = window.setTimeout(
      () => this.scheduleBreathCycle(),
      Math.round(cycleSec * 1000)
    );
  }
}

export const auscultationEngine = new AuscultationAudioEngine();
