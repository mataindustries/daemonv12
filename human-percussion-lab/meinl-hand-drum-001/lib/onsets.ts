/**
 * Stroke onset detection for hand-drum recordings.
 *
 * A hand stroke is a broadband contact click followed by the head's ring. The detector follows the energy above 2 kHz
 * (where the click lives and the ring has little energy) on a 1.45 ms grid:
 *  - a candidate frame rises at least `riseDb` over the minimum of the previous `lookbackMs`;
 *  - it is louder than the file's high-band noise floor by `floorMarginDb`;
 *  - it is not a small blip in the decay of a previous stroke: it must reach a peak-hold of earlier high-band energy,
 *    decaying at `holdDecayDbPerS`, minus `holdMarginDb`;
 *  - candidates within `mergeMs` of a detected onset belong to the same stroke (several fingers, a flam's grace).
 * Each onset is then refined to the first sample of the transient; a refined onset within `mergeMs` of the previous
 * one is dropped.
 */
import { db, percentile, powerSpectrum, bandPower } from './dsp.ts';

export interface OnsetOptions {
  hop: number; win: number; loHz: number; hiHz: number;
  riseDb: number; lookbackMs: number; floorMarginDb: number; holdDecayDbPerS: number; holdMarginDb: number; mergeMs: number;
}
export const DEFAULT_ONSET_OPTIONS: OnsetOptions = {
  hop: 64, win: 512, loHz: 2000, hiHz: 12000,
  riseDb: 8, lookbackMs: 12, floorMarginDb: 12, holdDecayDbPerS: 150, holdMarginDb: 14, mergeMs: 30,
};

export interface Onset {
  /** first sample of the transient */
  sample: number;
  /** peak high-band energy within 12 ms of the onset (dB, arbitrary reference) */
  strengthDb: number;
  /** rise of the high band over the preceding minimum (dB) */
  riseDb: number;
}

export interface OnsetAnalysis { onsets: Onset[]; hfDb: Float64Array; hfFloorDb: number; hop: number; win: number }

export function highBandEnvelope(x: Float64Array, sampleRate: number, o: OnsetOptions): Float64Array {
  const n = Math.max(0, Math.floor((x.length - o.win) / o.hop) + 1);
  const out = new Float64Array(n);
  for (let i = 0; i < n; i++) out[i] = db(bandPower(powerSpectrum(x, i * o.hop, o.win), sampleRate, o.win, o.loHz, o.hiHz));
  return out;
}

export function detectOnsets(x: Float64Array, sampleRate: number, options: Partial<OnsetOptions> = {}): OnsetAnalysis {
  const o = { ...DEFAULT_ONSET_OPTIONS, ...options };
  const hf = highBandEnvelope(x, sampleRate, o);
  const floor = percentile(hf, 0.1);
  const look = Math.max(1, Math.round((o.lookbackMs / 1000) * sampleRate / o.hop));
  const merge = Math.round((o.mergeMs / 1000) * sampleRate / o.hop);
  const peakWin = Math.round((0.012 * sampleRate) / o.hop);
  const decayPerFrame = (o.holdDecayDbPerS * o.hop) / sampleRate;
  const onsets: Onset[] = [];
  let hold = -Infinity, last = -Infinity;
  for (let i = 0; i < hf.length; i++) {
    const h = hf[i]!;
    if (i >= 1) {
      let lo = Infinity;
      for (let j = Math.max(0, i - look); j < i; j++) lo = Math.min(lo, hf[j]!);
      const rise = h - lo;
      if (rise >= o.riseDb && h >= floor + o.floorMarginDb && h >= hold - o.holdMarginDb && i - last > merge) {
        let peak = h;
        for (let j = i; j < Math.min(hf.length, i + peakWin); j++) peak = Math.max(peak, hf[j]!);
        const sample = refineOnset(x, i * o.hop, o.win, sampleRate);
        // Refinement can move two triggers of one stroke closer than the merge window: keep the first.
        const previous = onsets[onsets.length - 1];
        if (!previous || sample - previous.sample > (o.mergeMs / 1000) * sampleRate) onsets.push({ sample, strengthDb: peak, riseDb: rise });
        last = i;
      }
    }
    hold = Math.max(hold - decayPerFrame, h);
  }
  return { onsets, hfDb: hf, hfFloorDb: floor, hop: o.hop, win: o.win };
}

/**
 * First sample of the transient inside the analysis frame that triggered: the first sample whose magnitude exceeds
 * both five times the RMS of the 10 ms before the frame and 8 % of the frame's local peak (within 15 ms).
 */
export function refineOnset(x: Float64Array, frameStart: number, win: number, sampleRate: number): number {
  const pre = Math.round(0.01 * sampleRate);
  let ms = 0, count = 0;
  for (let i = Math.max(0, frameStart - pre); i < frameStart; i++) { ms += x[i]! * x[i]!; count++; }
  const preRms = Math.sqrt(ms / Math.max(1, count));
  const end = Math.min(x.length, frameStart + win + Math.round(0.015 * sampleRate));
  let peak = 0;
  for (let i = frameStart; i < end; i++) peak = Math.max(peak, Math.abs(x[i]!));
  const threshold = Math.max(5 * preRms, 0.08 * peak);
  for (let i = Math.max(0, frameStart); i < end; i++) if (Math.abs(x[i]!) > threshold) return i;
  return frameStart;
}
