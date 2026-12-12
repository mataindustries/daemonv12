/**
 * The sample bank: cutting planned strokes out of the verified sources, and the articulation map the instrument reads.
 *
 * Cutting uses only exact arithmetic on integers plus one rounding per sample: subtract the source's DC offset, apply
 * a polynomial fade (smoothstep) at both ends, round to PCM16. No normalisation, no denoising, no resampling, no
 * gain: a stroke keeps the level it was played at. The same plan and sources give byte-identical WAV files.
 */
import { createHash } from 'node:crypto';
import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import type { BankPlan, PlanSample } from './plan.ts';
import { encodeWav, parseWav } from './wav.ts';

export const BANK_DIR_NAME = 'bank';

/** Fade-in gain for frame i of n (smoothstep 3t^2 - 2t^3, t = (i + 1) / (n + 1) so neither end is exactly 0 or 1). */
export const fadeIn = (i: number, n: number) => { const t = (i + 1) / (n + 1); return t * t * (3 - 2 * t); };
/** Fade-out gain for frame i of the last n frames. */
export const fadeOut = (i: number, n: number) => fadeIn(n - 1 - i, n);

export interface CutResult { samples: Int16Array; peak: number }

/** Cut one planned sample from a mono source. `dcSum / dcFrames` is the source's exact DC offset in PCM units. */
export function cutSample(source: Int16Array, dcSum: number, dcFrames: number, p: Pick<PlanSample, 'start' | 'end' | 'fadeIn' | 'fadeOut'>): CutResult {
  if (!(p.start >= 0 && p.end <= source.length && p.end > p.start)) throw new RangeError(`cut ${p.start}..${p.end} outside the source (${source.length} frames)`);
  const n = p.end - p.start, dc = dcSum / dcFrames;
  if (p.fadeIn + p.fadeOut > n) throw new RangeError(`fades (${p.fadeIn} + ${p.fadeOut}) longer than the sample (${n})`);
  const out = new Int16Array(n);
  let peak = 0;
  for (let i = 0; i < n; i++) {
    let g = 1;
    if (i < p.fadeIn) g = fadeIn(i, p.fadeIn);
    else if (i >= n - p.fadeOut) g = fadeOut(i - (n - p.fadeOut), p.fadeOut);
    const v = Math.round((source[p.start + i]! - dc) * g);
    out[i] = v > 32767 ? 32767 : v < -32768 ? -32768 : v;
    peak = Math.max(peak, Math.abs(out[i]!));
  }
  return { samples: out, peak };
}

export interface BankSample {
  name: string;
  pitch: number;
  file: string;
  articulation: string;
  layer: number;
  rr: number;
  frames: number;
  /** frame of the stroke's first transient inside the WAV (the faded pre-roll comes before it) */
  onsetFrame: number;
  tail: string;
  tuningRatio: number;
  landingSeconds?: number;
  loudnessDb: number;
  peakDbfs: number;
  sha256: string;
  bytes: number;
  source: { id: string; start: number; end: number; onset: number };
  measured: PlanSample['measured'];
}

export interface BankLayer { layer: number; loudnessDb: [number, number]; samples: string[] }
export interface BankArticulation {
  name: string; source: string; description: string; open: boolean;
  /** loudness of the softest and hardest sample (dB, K-weighted, first 150 ms) */
  loudnessDb: [number, number];
  layers: BankLayer[];
}

export interface BankFile {
  schema: 'daemonv12.human-percussion-lab.bank/1';
  instrument: string;
  title: string;
  kit: string;
  sampleRate: number;
  referenceF0Hz: number;
  /** SHA-256 over the sample names and hashes, in kit order: one value pins the whole bank */
  fingerprint: string;
  articulations: BankArticulation[];
  samples: BankSample[];
}

export const sha256 = (bytes: Uint8Array) => createHash('sha256').update(bytes).digest('hex');

export function bankFingerprint(samples: { name: string; sha256: string }[]): string {
  return sha256(Buffer.from(samples.map(s => `${s.name}:${s.sha256}`).join('\n'), 'utf8'));
}

/** Build every WAV of the plan. Returns the kit, the bank map and the encoded files (path relative to the bank dir). */
export function buildBank(plan: BankPlan, sources: Map<string, Uint8Array>, title = 'MEINL HAND DRUM 001') {
  const decoded = new Map<string, { samples: Int16Array; sum: number }>();
  for (const [id, bytes] of sources) {
    const wav = parseWav(bytes);
    if (wav.channels !== 1 || wav.sampleRate !== plan.extract.sampleRate) throw new Error(`${id}: expected mono ${plan.extract.sampleRate} Hz`);
    let sum = 0;
    for (let i = 0; i < wav.samples.length; i++) sum += wav.samples[i]!;
    decoded.set(id, { samples: wav.samples, sum });
  }
  const files = new Map<string, Buffer>();
  const samples: BankSample[] = plan.samples.map((p, index) => {
    const src = decoded.get(p.source);
    if (!src) throw new Error(`plan needs source ${p.source}`);
    const cut = cutSample(src.samples, src.sum, src.samples.length, p);
    const wav = encodeWav({ sampleRate: plan.extract.sampleRate, channels: 1, frames: cut.samples.length, samples: cut.samples });
    const file = `samples/${p.name}.wav`;
    files.set(file, wav);
    return {
      name: p.name, pitch: index, file, articulation: p.articulation, layer: p.layer, rr: p.rr, frames: cut.samples.length,
      onsetFrame: p.onset - p.start, tail: p.tail, tuningRatio: p.tuningRatio, ...(p.landingSeconds !== undefined ? { landingSeconds: p.landingSeconds } : {}),
      loudnessDb: p.measured.loudnessDb, peakDbfs: Math.round(2000 * Math.log10(Math.max(1, cut.peak) / 32768)) / 100,
      sha256: sha256(wav), bytes: wav.length, source: { id: p.source, start: p.start, end: p.end, onset: p.onset }, measured: p.measured,
    };
  });
  const articulations: BankArticulation[] = plan.articulations.filter(a => a.layers.length).map(a => {
    const levels = a.layers.flatMap(l => l.samples.map(n => samples.find(s => s.name === n)!.loudnessDb));
    return {
      name: a.name, source: a.source, description: a.description, open: a.open,
      loudnessDb: [Math.min(...levels), Math.max(...levels)],
      layers: a.layers.map(l => ({ layer: l.layer, loudnessDb: l.loudnessDb, samples: l.samples })),
    };
  });
  const kit = { formatVersion: 1, samples: samples.map(s => ({ name: s.name, pitch: s.pitch, file: s.file })) };
  const bank: BankFile = {
    schema: 'daemonv12.human-percussion-lab.bank/1', instrument: plan.instrument, title, kit: 'kit.json',
    sampleRate: plan.extract.sampleRate, referenceF0Hz: plan.referenceF0Hz, fingerprint: bankFingerprint(samples), articulations, samples,
  };
  return { kit, bank, files };
}

export function loadBank(bankDir: string): BankFile {
  return JSON.parse(readFileSync(join(bankDir, 'bank.json'), 'utf8'));
}

/** Which bank WAVs are present and byte-identical to bank.json (the WAVs are rebuilt locally, never committed). */
export function verifyBankFiles(bankDir: string, bank = loadBank(bankDir)): { present: number; missing: string[]; mismatched: string[] } {
  const missing: string[] = [], mismatched: string[] = [];
  let present = 0;
  for (const s of bank.samples) {
    const path = join(bankDir, s.file);
    if (!existsSync(path)) { missing.push(s.file); continue; }
    if (sha256(readFileSync(path)) !== s.sha256) mismatched.push(s.file); else present++;
  }
  return { present, missing, mismatched };
}
