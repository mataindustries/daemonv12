/**
 * Transcription of a recorded hand-drum performance into an instrument score, so the instrument can play the same
 * performance back and be compared with the player (compare.ts).
 *
 * Every onset the analysis found is an event. A clean stroke is transcribed as the articulation whose recorded strokes
 * it most resembles (nearest centroid over measured features, scaled by the bank's within-articulation spread). A
 * secondary onset (one that falls into a ring, see analysis.ts) is decided from what it did to the drum:
 *  - its click is too weak to be heard over the ring: left out (finger buzz, a grace touch);
 *  - the ring's low band drops after it: the hand stayed on the head. A clear click makes it a muted stroke, a faint
 *    one a silent damp;
 *  - otherwise the head was struck again inside its own ring: a stroke, classified like the clean ones.
 * Velocity inverts the instrument's velocity law, so each stroke is asked for the loudness measured at that moment in
 * the recording. Timing is kept to the tick (0.52 ms at the transcription tempo).
 *
 * Pure functions: the measurements come in, a score and a per-event account go out.
 */
import type { BankFile } from './bank.ts';
import type { StrokeFeatures } from './features.ts';
import { DEFAULTS, SCORE_SCHEMA, type NoteTuple, type Score } from './instrument.ts';

export const TRANSCRIBE = {
  /** 120 BPM: one beat is 0.5 s, one tick 0.52 ms */
  bpm: 120,
  /** secondary onsets whose click (high-band strength, onset detector scale) is below this are left out */
  minClickDb: 5,
  /** a secondary onset after which the 80-1000 Hz band falls at least this much within 40 ms: the hand stayed on the
   *  head (smaller drops are a new stroke taking over the old ring) */
  dampDropDb: -9,
  /** a stroke farther than this from every articulation (in within-articulation standard deviations) is not one */
  maxDistance: 5,
  /** the roll strokes' recordings end where the next roll stroke began (0.07-0.30 s, median 0.16 s): a stroke
   *  followed by a longer gap takes the nearest articulation that was recorded with its whole ring */
  rollMaxGapSeconds: 0.15,
  /** the score plays this many dB under the recorded level (velocity still asks for the recorded loudness): the
   *  library's attacks have more crest than the freestyle's, and at the recorded level overlapping rings reach full scale */
  levelDb: -6,
} as const;

export const FEATURES = ['log2 transient centroid', 'high-band ratio dB', 'log2 body centroid', 'tone - fundamental dB', 'third - fundamental dB', 'fundamental Hz'] as const;

type Measured = Pick<StrokeFeatures, 'transientCentroidHz' | 'highRatioDb' | 'bodyCentroidHz' | 'toneDb' | 'thirdDb' | 'fundamentalDb' | 'fundamentalHz'>;

/** Feature vector of a stroke; `tuningRatio` brings strokes recorded at another head tension to the reference pitch. */
export function featureVector(f: Measured, tuningRatio = 1): number[] {
  return [Math.log2(f.transientCentroidHz), f.highRatioDb, Math.log2(f.bodyCentroidHz), f.toneDb - f.fundamentalDb, f.thirdDb - f.fundamentalDb, f.fundamentalHz * tuningRatio];
}

export interface Centroids { articulations: string[]; centers: number[][]; scale: number[]; counts: number[] }

type AnalysisLike = { sources: { id: string; strokes: (Measured & { onset: number })[] }[] };

/** Articulation centroids from the bank's own strokes (their full measurements are in the analysis). */
export function trainCentroids(bank: BankFile, analysis: AnalysisLike): Centroids {
  const byArt = new Map<string, number[][]>();
  for (const s of bank.samples) {
    if (s.landingSeconds !== undefined) continue; // a phrase (the swell), not a stroke
    const stroke = analysis.sources.find(a => a.id === s.source.id)?.strokes.find(t => t.onset === s.source.onset);
    if (!stroke) throw new Error(`sample ${s.name}: no analysed stroke at ${s.source.id}:${s.source.onset}`);
    if (!byArt.has(s.articulation)) byArt.set(s.articulation, []);
    byArt.get(s.articulation)!.push(featureVector(stroke, s.tuningRatio));
  }
  const articulations = [...byArt.keys()].sort();
  const dims = FEATURES.length;
  const centers = articulations.map(a => {
    const rows = byArt.get(a)!;
    return Array.from({ length: dims }, (_, d) => rows.reduce((t, r) => t + r[d]!, 0) / rows.length);
  });
  const scale = Array.from({ length: dims }, (_, d) => {
    let ss = 0, n = 0;
    articulations.forEach((a, k) => { for (const r of byArt.get(a)!) { ss += (r[d]! - centers[k]![d]!) ** 2; n++; } });
    return Math.sqrt(ss / n) || 1;
  });
  return { articulations, centers, scale, counts: articulations.map(a => byArt.get(a)!.length) };
}

export function classify(c: Centroids, v: number[], exclude: ReadonlySet<string> = new Set()): { articulation: string; distance: number; runnerUp: string; runnerUpDistance: number } {
  const d = c.centers.map(ctr => Math.sqrt(ctr.reduce((t, x, i) => t + ((v[i]! - x) / c.scale[i]!) ** 2, 0)));
  const order = d.map((_, i) => i).filter(i => !exclude.has(c.articulations[i]!))
    .sort((a, b) => d[a]! - d[b]! || (c.articulations[a]! < c.articulations[b]! ? -1 : 1));
  return { articulation: c.articulations[order[0]!]!, distance: d[order[0]!]!, runnerUp: c.articulations[order[1]!]!, runnerUpDistance: d[order[1]!]! };
}

/** The velocity that makes the instrument aim at `loudnessDb` (the inverse of its velocity law), and what it misses. */
export function velocityFor(bank: BankFile, articulation: string, loudnessDb: number, rangeDb: number = DEFAULTS.dynamicRangeDb) {
  const a = bank.articulations.find(x => x.name === articulation);
  if (!a) throw new Error(`unknown articulation ${articulation}`);
  const max = a.loudnessDb[1];
  const raw = 1 + (loudnessDb - max) / rangeDb;
  const velocity = Math.round(Math.min(1, Math.max(0.01, raw)) * 1e4) / 1e4;
  return { velocity, targetDb: max + rangeDb * (velocity - 1), clampedDb: Math.round((loudnessDb - (max + rangeDb * (velocity - 1))) * 100) / 100 };
}

export interface PerformanceEvent {
  /** onset, in samples of the recording */
  sample: number;
  kind: 'stroke' | 'secondary';
  /** high-band strength of the click (onset detector scale) */
  clickDb: number;
  /** 80-1000 Hz band 40 ms after the onset relative to 25 ms before it; null when the next onset is too close */
  lowDropDb: number | null;
  /** loudness measured in the recording from this onset to 150 ms or the next transcribed onset */
  loudnessDb: number;
  features: Measured;
}

export type Decision = 'stroke' | 'ghost' | 'muted' | 'damp' | 'omitted';

export interface TranscribedEvent {
  seconds: number;
  kind: PerformanceEvent['kind'];
  decision: Decision;
  reason: string;
  articulation: string | null;
  distance: number | null;
  runnerUp: string | null;
  loudnessDb: number;
  velocity: number | null;
  /** recorded loudness the instrument cannot reach with this articulation (+ louder than its hardest stroke) */
  clampedDb: number | null;
}

export type EventDecision = { decision: Decision; reason: string; articulation: string | null; distance: number | null; runnerUp: string | null };
export const sounds = (d: { decision: Decision }) => d.decision === 'stroke' || d.decision === 'ghost' || d.decision === 'muted';

/** Decide what one event was, from its click, its effect on the ring and its features (never from its loudness). */
export function decide(e: Omit<PerformanceEvent, 'loudnessDb'>, c: Centroids, exclude?: ReadonlySet<string>): EventDecision {
  const T = TRANSCRIBE;
  const k = classify(c, featureVector(e.features), exclude);
  const asStroke = (decision: Decision, reason: string): EventDecision => k.distance > T.maxDistance
    ? { decision: 'omitted', reason: `unlike any recorded articulation (distance ${k.distance.toFixed(1)})`, articulation: null, distance: k.distance, runnerUp: null }
    : { decision, reason, articulation: k.articulation, distance: k.distance, runnerUp: k.runnerUp };
  if (e.kind === 'stroke') return asStroke('stroke', 'clean stroke');
  const damped = e.lowDropDb !== null && e.lowDropDb <= T.dampDropDb;
  if (damped && e.clickDb >= T.minClickDb) return { decision: 'muted', reason: `click ${e.clickDb.toFixed(1)} dB, ring falls ${(-e.lowDropDb!).toFixed(1)} dB`, articulation: 'mute', distance: null, runnerUp: null };
  if (damped) return { decision: 'damp', reason: `faint click, ring falls ${(-e.lowDropDb!).toFixed(1)} dB`, articulation: null, distance: null, runnerUp: null };
  if (e.clickDb < T.minClickDb) return { decision: 'omitted', reason: `click ${e.clickDb.toFixed(1)} dB under the ring (< ${T.minClickDb})`, articulation: null, distance: null, runnerUp: null };
  return asStroke('ghost', 'stroke inside the ring');
}

/** Decide every event of a performance (in time order), including the roll rule that looks at the next stroke. */
export function decideAll(events: Omit<PerformanceEvent, 'loudnessDb'>[], c: Centroids, sampleRate: number): EventDecision[] {
  const decisions = events.map(e => decide(e, c));
  decisions.forEach((d, i) => {
    if (d.articulation !== 'roll') return;
    const next = decisions.findIndex((x, j) => j > i && sounds(x));
    const gap = next < 0 ? Infinity : (events[next]!.sample - events[i]!.sample) / sampleRate;
    if (gap <= TRANSCRIBE.rollMaxGapSeconds) return;
    const again = decide(events[i]!, c, new Set(['roll']));
    decisions[i] = { ...again, reason: `${again.reason}; nearest was roll, but ${Number.isFinite(gap) ? `${gap.toFixed(2)} s pass before the next stroke` : 'nothing follows'} (roll strokes were recorded without their ring)` };
  });
  return decisions;
}

/** Score and account for a performance: `events` in time order with loudness measured, `decisions` from decideAll. */
export function transcribe(events: PerformanceEvent[], decisions: EventDecision[], bank: BankFile, o: { sampleRate: number; title: string; description?: string }) {
  const T = TRANSCRIBE, notes: NoteTuple[] = [], account: TranscribedEvent[] = [];
  for (const [i, e] of events.entries()) {
    const d = decisions[i]!;
    const seconds = e.sample / o.sampleRate, beat = Math.round(seconds * (T.bpm / 60) * 1e5) / 1e5;
    let velocity: number | null = null, clampedDb: number | null = null;
    if (d.decision === 'damp') notes.push([beat, 0, 'damp', 0]);
    else if (d.articulation) {
      const v = velocityFor(bank, d.articulation, e.loudnessDb);
      velocity = v.velocity; clampedDb = v.clampedDb;
      notes.push([beat, 0, d.articulation, velocity]);
    }
    account.push({ seconds: Math.round(seconds * 1e5) / 1e5, kind: e.kind, ...d, distance: d.distance === null ? null : Math.round(d.distance * 100) / 100,
      loudnessDb: Math.round(e.loudnessDb * 100) / 100, velocity, clampedDb });
  }
  const score: Score = {
    schema: SCORE_SCHEMA, title: o.title, ...(o.description ? { description: o.description } : {}),
    bpm: T.bpm, beatsPerBar: 4, seed: 1, level: T.levelDb, damping: 'natural', notes,
  };
  return { score, account };
}
