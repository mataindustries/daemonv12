/**
 * Per-stroke measurements: transient shape, amplitude and loudness, spectral character, resonance (mode balance and
 * pitch), noise, decay and the room each stroke had before the next one. Every value is a plain signal statistic.
 */
import { ampDb, bandPower, centroid, db, filter, kWeighting, meanSquare, peakFrequency, powerSpectrum, rmsEnvelopeDb } from './dsp.ts';

/** Measured drum modes (Hz) the features look at; the fundamental is re-measured per stroke. */
export const MODES = { fundamental: [95, 160], third: [355, 385], tone: [452, 482] } as const;

export interface StrokeFeatures {
  onset: number;              // first transient sample
  nextOnset: number | null;   // next detected onset in the same file
  gapMs: number | null;       // room before the next onset
  peakDbfs: number;           // sample peak within 60 ms
  peakOffsetMs: number;       // onset -> sample peak
  attackMs: number;           // onset -> maximum of the 2 ms RMS envelope (within 60 ms)
  loudnessDb: number;         // K-weighted mean square over the first 150 ms (or up to the next onset), LUFS-like scale
  energyDb: number;           // K-weighted energy of the whole natural stroke, dB re one full-scale second
  crestDb: number;            // peak over RMS, first 100 ms
  clipped: number;            // source samples at or beyond full scale (|s| >= 32767) inside the stroke
  transientCentroidHz: number;// spectral centroid of the first 23 ms
  bodyCentroidHz: number;     // spectral centroid 30-230 ms
  highRatioDb: number;        // energy above 2 kHz relative to total, first 23 ms
  fundamentalHz: number;      // strongest peak 95-160 Hz, 30-400 ms
  fundamentalDb: number;      // 95-160 Hz band relative to total, 30-400 ms
  thirdDb: number;            // 355-385 Hz band relative to total, 30-400 ms
  toneDb: number;             // 452-482 Hz band relative to total, 30-400 ms
  decay20Ms: number | null;   // time for the 10 ms RMS envelope to fall 20 dB below its peak
  decay40Ms: number | null;   // ... 40 dB below its peak
  t60Ms: number | null;       // reverberation-style T60 from the -5..-25 dB slope of the envelope
  naturalEndMs: number;       // where the stroke meets the noise floor (+4 dB) or the next onset
  truncatedByNextDb: number | null; // envelope level (re peak) at the next onset when it comes before the floor
  preRollDb: number;          // RMS of the 20 ms before the onset (residual ring or noise)
  maskingDb: number;          // preRollDb relative to the stroke's first-50 ms RMS (contamination by the previous ring)
  lowGainDb: number;          // 80-1000 Hz energy gain across the onset (25 ms after vs 25 ms before)
}

export interface StrokeContext { x: Float64Array; xk: Float64Array; raw: Int16Array; sampleRate: number; noiseFloorDb: number }

export function strokeContext(x: Float64Array, raw: Int16Array, sampleRate: number, noiseFloorDb: number): StrokeContext {
  return { x, xk: filter(x, kWeighting(sampleRate)), raw, sampleRate, noiseFloorDb };
}

const ms = (frames: number, sr: number) => (1000 * frames) / sr;
const frames = (milliseconds: number, sr: number) => Math.round((milliseconds * sr) / 1000);

export function measureStroke(c: StrokeContext, onset: number, nextOnset: number | null): StrokeFeatures {
  const { x, xk, raw, sampleRate: sr } = c;
  const limit = nextOnset ?? x.length;
  let peak = 0, peakAt = onset;
  for (let i = onset; i < Math.min(limit, onset + frames(60, sr)); i++) if (Math.abs(x[i]!) > peak) { peak = Math.abs(x[i]!); peakAt = i; }
  // 2 ms RMS envelope for the attack
  let best = -Infinity, bestAt = onset;
  for (let i = onset; i < Math.min(limit, onset + frames(60, sr)); i += 22) {
    const v = meanSquare(x, i, i + 88);
    if (v > best) { best = v; bestAt = i + 44; }
  }
  const loudEnd = Math.min(limit, onset + frames(150, sr));
  const loudnessDb = -0.691 + db(meanSquare(xk, onset, loudEnd));
  const rms100 = Math.sqrt(meanSquare(x, onset, Math.min(limit, onset + frames(100, sr))));
  // decay envelope: 10 ms RMS on a 5 ms grid from the onset to the next onset or 4 s
  const envEnd = Math.min(limit, onset + frames(4000, sr));
  const env = rmsEnvelopeDb(x, frames(5, sr), frames(10, sr), onset, envEnd);
  let envPeak = -Infinity, envPeakAt = 0;
  for (let k = 0; k < Math.min(env.length, 20); k++) if (env[k]! > envPeak) { envPeak = env[k]!; envPeakAt = k; }
  const firstBelow = (dropDb: number): number | null => {
    for (let k = envPeakAt; k < env.length; k++) if (env[k]! <= envPeak - dropDb) return k;
    return null;
  };
  const k20 = firstBelow(20), k40 = firstBelow(40);
  const floorLevel = c.noiseFloorDb + 4;
  let endK: number | null = null;
  for (let k = envPeakAt; k < env.length; k++) if (env[k]! <= floorLevel) { endK = k; break; }
  // T60 from a least-squares line through the envelope between -5 and -25 dB re peak
  let t60: number | null = null;
  {
    const k5 = firstBelow(5), k25 = firstBelow(25);
    if (k5 !== null && k25 !== null && k25 - k5 >= 3) {
      let sx = 0, sy = 0, sxx = 0, sxy = 0, n = 0;
      for (let k = k5; k <= k25; k++) { const t = k * 5; sx += t; sy += env[k]!; sxx += t * t; sxy += t * env[k]!; n++; }
      const slope = (n * sxy - sx * sy) / (n * sxx - sx * sx); // dB per ms
      if (slope < 0) t60 = -60 / slope;
    }
  }
  const naturalEndMs = endK !== null ? endK * 5 + 10 : ms(envEnd - onset, sr);
  let truncatedByNextDb: number | null = null;
  if (nextOnset !== null && endK === null && env.length) truncatedByNextDb = env[env.length - 1]! - envPeak;
  let clipped = 0;
  const clipEnd = endK !== null ? onset + frames(naturalEndMs, sr) : limit;
  for (let i = onset; i < Math.min(clipEnd, raw.length); i++) if (raw[i]! >= 32767 || raw[i]! <= -32768) clipped++;
  // spectra
  const tSpec = powerSpectrum(x, onset, 1024, 4096);
  const tTotal = bandPower(tSpec, sr, 4096, 20, 20000);
  const bodyStart = onset + frames(30, sr), bodyLen = Math.min(frames(370, sr), Math.max(0, limit - bodyStart));
  const bWin = bodyLen >= 4096 ? 16384 : 4096;
  const bSpec = powerSpectrum(x, bodyStart, Math.min(bWin, Math.max(256, bodyLen)), 32768);
  const bTotal = bandPower(bSpec, sr, 32768, 20, 20000);
  const rel = (lo: number, hi: number) => db(bandPower(bSpec, sr, 32768, lo, hi)) - db(bTotal);
  const f0 = peakFrequency(bSpec, sr, 32768, MODES.fundamental[0], MODES.fundamental[1]);
  const preRms = meanSquare(x, onset - frames(20, sr), onset);
  const preRollDb = db(preRms);
  const early = meanSquare(x, onset, Math.min(limit, onset + frames(50, sr)));
  const lowBefore = lowBandPower(x, onset - frames(25, sr), sr), lowAfter = lowBandPower(x, onset, sr);
  return {
    onset, nextOnset, gapMs: nextOnset !== null ? ms(nextOnset - onset, sr) : null,
    peakDbfs: ampDb(peak), peakOffsetMs: ms(peakAt - onset, sr), attackMs: ms(bestAt - onset, sr),
    loudnessDb, energyDb: db(sumSquare(xk, onset, onset + frames(naturalEndMs, sr), limit) / sr),
    crestDb: ampDb(peak) - ampDb(rms100), clipped,
    transientCentroidHz: centroid(tSpec, sr, 4096), bodyCentroidHz: centroid(bSpec, sr, 32768),
    highRatioDb: db(bandPower(tSpec, sr, 4096, 2000, 20000)) - db(tTotal),
    fundamentalHz: f0.hz, fundamentalDb: rel(MODES.fundamental[0], MODES.fundamental[1]),
    thirdDb: rel(MODES.third[0], MODES.third[1]), toneDb: rel(MODES.tone[0], MODES.tone[1]),
    decay20Ms: k20 !== null ? (k20 - envPeakAt) * 5 : null, decay40Ms: k40 !== null ? (k40 - envPeakAt) * 5 : null, t60Ms: t60,
    naturalEndMs, truncatedByNextDb, preRollDb, maskingDb: preRollDb - db(early),
    lowGainDb: db(lowAfter) - db(lowBefore),
  };
}

function sumSquare(x: Float64Array, a: number, b: number, limit: number): number {
  let s = 0;
  for (let i = Math.max(0, a); i < Math.min(x.length, b, limit); i++) s += x[i]! * x[i]!;
  return s;
}
function lowBandPower(x: Float64Array, start: number, sr: number): number {
  const spec = powerSpectrum(x, start, 1024, 4096);
  return bandPower(spec, sr, 4096, 80, 1000);
}
