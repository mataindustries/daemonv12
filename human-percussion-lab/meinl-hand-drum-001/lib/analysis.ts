/**
 * Source analysis: DC offset, noise floor, stroke onsets and per-stroke features for one recording.
 *
 * Segmentation has two passes. Every detected onset is measured; onsets that add almost no energy over the ring they
 * fall into (masking above SECONDARY.maskingDb) and do not excite the drumhead's band (low-band gain below
 * SECONDARY.lowGainDb) are secondary events: a finger buzzing against the head, a hand lifting off, a light brush.
 * They are listed, then removed, and the strokes around them are measured again so each stroke owns its whole ring.
 */
import { percentile, rmsEnvelopeDb } from './dsp.ts';
import { measureStroke, strokeContext, type StrokeFeatures } from './features.ts';
import { detectOnsets, DEFAULT_ONSET_OPTIONS, type Onset, type OnsetOptions } from './onsets.ts';
import { parseWav } from './wav.ts';

/** An onset is secondary when it is both buried in the previous ring and does not excite the head's low band. */
export const SECONDARY = { maskingDb: -6, lowGainDb: 6 } as const;

export type Stroke = StrokeFeatures & { index: number; strengthDb: number; riseDb: number };
export interface SecondaryEvent { sample: number; maskingDb: number; lowGainDb: number; strengthDb: number; insideStroke: number | null }

export interface SourceAnalysis {
  id: string;
  frames: number;
  sampleRate: number;
  /** exact DC offset: sum of all PCM values and the frame count (the offset is sum / frames, in PCM units) */
  dc: { sum: number; frames: number; pcm: number };
  /** 5th percentile of the 10 ms RMS envelope (dBFS): this file's noise floor in quiet passages */
  noiseFloorDb: number;
  /** floor the strokes were measured against (the chain floor shared by all recordings) */
  measuredAgainstFloorDb: number;
  onsetOptions: OnsetOptions;
  strokes: Stroke[];
  secondary: SecondaryEvent[];
}

/** DC-free float copy of a mono PCM16 recording, values in PCM units / 32768. */
export function dcFreeMono(samples: Int16Array, dcPcm: number): Float64Array {
  const x = new Float64Array(samples.length);
  for (let i = 0; i < samples.length; i++) x[i] = (samples[i]! - dcPcm) / 32768;
  return x;
}

export function analyzeSource(id: string, bytes: Uint8Array, floorOverrideDb?: number, options: Partial<OnsetOptions> = {}): SourceAnalysis {
  const wav = parseWav(bytes);
  if (wav.channels !== 1) throw new Error(`${id}: expected mono source`);
  let sum = 0;
  for (let i = 0; i < wav.samples.length; i++) sum += wav.samples[i]!;
  const dcPcm = sum / wav.frames;
  const x = dcFreeMono(wav.samples, dcPcm);
  const env = rmsEnvelopeDb(x, 220, 441);
  const fileFloor = percentile(env, 0.05);
  const floor = floorOverrideDb ?? fileFloor;
  const onsetOptions = { ...DEFAULT_ONSET_OPTIONS, ...options };
  const det = detectOnsets(x, wav.sampleRate, onsetOptions);
  const ctx = strokeContext(x, wav.samples, wav.sampleRate, floor);
  const measureAll = (onsets: Onset[]) => onsets.map((o, i) => measureStroke(ctx, o.sample, onsets[i + 1]?.sample ?? null));
  const first = measureAll(det.onsets);
  const isSecondary = (f: StrokeFeatures) => f.maskingDb > SECONDARY.maskingDb && f.lowGainDb < SECONDARY.lowGainDb;
  const kept = det.onsets.filter((_, i) => !isSecondary(first[i]!));
  const second = measureAll(kept);
  const strokes = kept.map((o, index) => ({ index, strengthDb: o.strengthDb, riseDb: o.riseDb, ...second[index]! }));
  const secondary = det.onsets.flatMap((o, i) => {
    const f = first[i]!;
    if (!isSecondary(f)) return [];
    let inside: number | null = null;
    for (const s of strokes) if (s.onset < o.sample) inside = s.index;
    return [{ sample: o.sample, maskingDb: f.maskingDb, lowGainDb: f.lowGainDb, strengthDb: o.strengthDb, insideStroke: inside }];
  });
  return {
    id, frames: wav.frames, sampleRate: wav.sampleRate, dc: { sum, frames: wav.frames, pcm: dcPcm },
    noiseFloorDb: fileFloor, measuredAgainstFloorDb: floor, onsetOptions, strokes, secondary,
  };
}
