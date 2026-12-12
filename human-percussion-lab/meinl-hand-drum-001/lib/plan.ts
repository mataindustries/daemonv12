/**
 * Bank plan: from the stroke analysis to an explicit, frame-exact extraction plan.
 *
 * The plan is a pure function of analysis/strokes.json, so it can be reviewed and diffed before any audio is cut.
 * For every analysed stroke it records the decision (selected, reserve, excluded, unassigned) and why. For every
 * selected stroke it records the source frames to copy, the fades and the measured character the instrument uses.
 */
import type { SourceAnalysis, Stroke } from './analysis.ts';
import { ARTICULATIONS, ARTICULATION_INFO, articulationOf, exclusionReasons, RULES, tailClass, type Articulation, type TailClass } from './classify.ts';
import { median } from './dsp.ts';
import { chooseLayers, LAYERS } from './layers.ts';

export interface StrokeAnalysisFile { schema: string; instrument: string; chainFloorDb: number; sources: SourceAnalysis[] }

/** Extraction: a short faded pre-roll, the stroke, its natural tail; unity gain, DC removed, never normalised. */
export const EXTRACT = {
  sampleRate: 44100,
  preRollFrames: 88,      // 2.0 ms before the detected onset, so the first rise of the contact is kept
  fadeInFrames: 66,       // smoothstep from silence over the first 1.5 ms of the pre-roll; unity 0.5 ms before the onset
  guardFrames: 220,       // a cut tail ends 5 ms before the next stroke's onset
  tailPadMs: 50,          // a complete tail continues 50 ms past the point where it meets the noise floor
  completeFadeMs: 100,    // ... and fades over its last 100 ms (or 30 % of the sample), where it is already at the floor
  completeFadeShare: 0.3,
  cutFadeShare: 0.4,      // a cut tail fades over its last 40 %, between 30 and 200 ms
  cutFadeMinMs: 30,
  cutFadeMaxMs: 200,
  maxSeconds: 4,
} as const;

/** ROLLS was recorded with the head lower (115 Hz instead of 123 Hz); its strokes are played back on the same drum. */
export const TUNING_CORRECTED_SOURCES = ['rolls'] as const;

/**
 * The recorded roll's crescendo, kept whole as one phrase sample (a gesture, not a stroke). Read off the ROLLS stroke
 * table: the accelerando reaches ten strokes a second from 13.06 s, swells to the accent at 16.66 s, and the player then
 * pauses for the first time (857 ms). The phrase ends 5 ms before the next stroke.
 */
export const ROLL_SWELL = { name: 'roll-swell', source: 'rolls', fromSeconds: 13.06, landingSeconds: 16.66, fadeOutMs: 250 } as const;

export type DecisionStatus = 'selected' | 'reserve' | 'excluded' | 'unassigned';
export interface Decision {
  source: string; onset: number; seconds: number; articulation: Articulation | null; status: DecisionStatus;
  reasons: string[]; loudnessDb: number; layer?: number; sample?: string; score?: number;
}

export interface PlanSample {
  name: string;
  articulation: Articulation | 'roll-swell';
  layer: number;
  rr: number;
  source: string;
  onset: number;
  start: number;
  end: number;
  fadeIn: number;
  fadeOut: number;
  tail: TailClass | 'phrase';
  /** playbackRate that puts this sample on the reference tuning (1 = recorded tuning) */
  tuningRatio: number;
  /** for a phrase: seconds from the sample start to its landing accent (at the recorded rate) */
  landingSeconds?: number;
  measured: {
    loudnessDb: number; peakDbfs: number; attackMs: number; crestDb: number; transientCentroidHz: number; highRatioDb: number;
    fundamentalHz: number; toneDominanceDb: number; decay20Ms: number | null; t60Ms: number | null; naturalEndMs: number;
    maskingDb: number; cutAtDb: number | null;
  };
}

export interface PlanLayer { layer: number; loudnessDb: [number, number]; candidates: number; samples: string[] }
export interface PlanArticulation {
  name: Articulation | 'roll-swell'; source: string; description: string; open: boolean;
  strokes: number; usable: number; layerRule: string; layers: PlanLayer[];
}
export interface BankPlan {
  schema: 'daemonv12.human-percussion-lab.bank-plan/1';
  instrument: string;
  referenceF0Hz: number;
  tuning: Record<string, { recordedF0Hz: number; ratio: number; semitones: number }>;
  extract: typeof EXTRACT;
  rules: typeof RULES;
  layers: typeof LAYERS;
  articulations: PlanArticulation[];
  samples: PlanSample[];
  decisions: Decision[];
}

const TAIL_PENALTY: Record<TailClass, number> = { complete: 0, long: 3, shortened: 8, choked: 20 };
const round = (v: number, d = 3) => Math.round(v * 10 ** d) / 10 ** d;
const msToFrames = (ms: number) => Math.round((ms * EXTRACT.sampleRate) / 1000);

function window(s: Stroke, frames: number) {
  const start = s.onset - EXTRACT.preRollFrames;
  const limit = Math.min(frames, s.onset + EXTRACT.maxSeconds * EXTRACT.sampleRate, s.nextOnset === null ? Infinity : s.nextOnset - EXTRACT.guardFrames);
  if (s.truncatedByNextDb === null) {
    const end = Math.min(limit, s.onset + msToFrames(s.naturalEndMs + EXTRACT.tailPadMs));
    const fadeOut = Math.round(Math.min(msToFrames(EXTRACT.completeFadeMs), EXTRACT.completeFadeShare * (end - s.onset)));
    return { start, end, fadeOut };
  }
  const end = limit, length = end - s.onset;
  const fadeOut = Math.round(Math.min(msToFrames(EXTRACT.cutFadeMaxMs), Math.max(msToFrames(EXTRACT.cutFadeMinMs), EXTRACT.cutFadeShare * length)));
  return { start, end, fadeOut };
}

function measured(s: Stroke): PlanSample['measured'] {
  return {
    loudnessDb: s.loudnessDb, peakDbfs: s.peakDbfs, attackMs: s.attackMs, crestDb: s.crestDb, transientCentroidHz: s.transientCentroidHz,
    highRatioDb: s.highRatioDb, fundamentalHz: s.fundamentalHz, toneDominanceDb: round(s.toneDb - s.fundamentalDb), decay20Ms: s.decay20Ms,
    t60Ms: s.t60Ms, naturalEndMs: s.naturalEndMs, maskingDb: s.maskingDb, cutAtDb: s.truncatedByNextDb,
  };
}

export function buildPlan(analysis: StrokeAnalysisFile): BankPlan {
  const sources = new Map(analysis.sources.map(s => [s.id, s]));
  const decisions: Decision[] = [];
  const candidates = new Map<Articulation, { s: Stroke; source: SourceAnalysis; d: Decision; score: number; win: ReturnType<typeof window> }[]>();
  const counts = new Map<Articulation, number>();
  for (const sourceId of [...new Set(Object.values(ARTICULATION_INFO).map(i => i.source))]) {
    const source = sources.get(sourceId);
    if (!source) throw new Error(`analysis has no source ${sourceId}`);
    for (const s of source.strokes) {
      const art = articulationOf(sourceId, s);
      const d: Decision = { source: sourceId, onset: s.onset, seconds: round(s.onset / source.sampleRate), articulation: art, status: 'unassigned', reasons: [], loudnessDb: s.loudnessDb };
      decisions.push(d);
      if (!art) { d.reasons.push('between the measured families of this recording'); continue; }
      counts.set(art, (counts.get(art) ?? 0) + 1);
      d.reasons = exclusionReasons(art, s);
      if (d.reasons.length) { d.status = 'excluded'; continue; }
      const win = window(s, source.frames);
      const contacts = source.secondary.filter(e => e.sample > s.onset && e.sample < win.end);
      const second = contacts.find(e => e.maskingDb < RULES.maxContactMaskingDb);
      if (second) {
        d.status = 'excluded';
        d.reasons = [`second stroke ${Math.round((1000 * (second.sample - s.onset)) / source.sampleRate)} ms into the sample (adds ${(-second.maskingDb).toFixed(1)} dB to the ring)`];
        continue;
      }
      const events = contacts.length;
      const score = round(s.maskingDb + TAIL_PENALTY[tailClass(s)] + 4 * events);
      d.score = score; d.status = 'reserve';
      if (events) d.reasons.push(`${events} secondary event(s) in the tail`);
      const list = candidates.get(art) ?? [];
      list.push({ s, source, d, score, win });
      candidates.set(art, list);
    }
  }
  // reference tuning: the open head strokes recorded at the session tuning
  const openHead = (['center', 'edge', 'edge-ring', 'slap'] as const).flatMap(a => (candidates.get(a) ?? []).map(c => c.s.fundamentalHz));
  const referenceF0Hz = round(median(openHead), 2);
  const tuning: BankPlan['tuning'] = {};
  for (const id of TUNING_CORRECTED_SOURCES) {
    const usable = [...candidates.values()].flat().filter(c => c.source.id === id).map(c => c.s.fundamentalHz);
    const recordedF0Hz = round(median(usable), 2), ratio = round(referenceF0Hz / recordedF0Hz, 6);
    tuning[id] = { recordedF0Hz, ratio, semitones: round(12 * Math.log2(ratio), 2) };
  }
  const ratioFor = (sourceId: string) => tuning[sourceId]?.ratio ?? 1;

  const samples: PlanSample[] = [], articulations: PlanArticulation[] = [];
  for (const art of ARTICULATIONS) {
    const info = ARTICULATION_INFO[art];
    const list = (candidates.get(art) ?? []).sort((a, b) => a.s.loudnessDb - b.s.loudnessDb || a.s.onset - b.s.onset);
    // a stroke far outside the articulation's played range (a touch, a stray hit) does not get a layer of its own
    for (let changed = true; changed && list.length > 2;) {
      changed = false;
      const low = list[1]!.s.loudnessDb - list[0]!.s.loudnessDb, high = list[list.length - 1]!.s.loudnessDb - list[list.length - 2]!.s.loudnessDb;
      for (const [gap, index, word] of [[low, 0, 'softer'], [high, list.length - 1, 'louder']] as const) {
        if (gap <= RULES.isolatedGapDb) continue;
        const [c] = list.splice(index, 1);
        c!.d.status = 'excluded'; c!.d.reasons = [`isolated: ${gap.toFixed(1)} dB ${word} than any other usable ${art} stroke`];
        delete c!.d.score; changed = true;
        break;
      }
    }
    const plan: PlanArticulation = { name: art, source: info.source, description: info.description, open: info.open, strokes: counts.get(art) ?? 0, usable: list.length, layerRule: 'no usable strokes', layers: [] };
    articulations.push(plan);
    if (!list.length) continue;
    const choice = chooseLayers(list.map(c => c.s.loudnessDb));
    plan.layerRule = choice.rule;
    choice.starts.forEach((startIndex, g) => {
      const members = list.slice(startIndex, choice.starts[g + 1] ?? list.length);
      const ranked = [...members].sort((a, b) => a.score - b.score || a.s.onset - b.s.onset);
      const chosen = ranked.slice(0, LAYERS.roundRobinCap).sort((a, b) => a.s.loudnessDb - b.s.loudnessDb || a.s.onset - b.s.onset);
      const layer: PlanLayer = { layer: g + 1, loudnessDb: [chosen[0]!.s.loudnessDb, chosen[chosen.length - 1]!.s.loudnessDb], candidates: members.length, samples: [] };
      plan.layers.push(layer);
      for (const m of members) { m.d.layer = g + 1; m.d.status = 'reserve'; }
      chosen.forEach((m, rr) => {
        const name = `${art}-${g + 1}${String.fromCharCode(97 + rr)}`;
        m.d.status = 'selected'; m.d.sample = name;
        layer.samples.push(name);
        samples.push({
          name, articulation: art, layer: g + 1, rr, source: m.source.id, onset: m.s.onset, start: m.win.start, end: m.win.end,
          fadeIn: EXTRACT.fadeInFrames, fadeOut: m.win.fadeOut, tail: tailClass(m.s), tuningRatio: ratioFor(m.source.id), measured: measured(m.s),
        });
      });
    });
  }
  // the recorded roll crescendo as one phrase
  const rolls = sources.get(ROLL_SWELL.source)!;
  const near = (t: number) => rolls.strokes.reduce((a, b) => (Math.abs(b.onset / rolls.sampleRate - t) < Math.abs(a.onset / rolls.sampleRate - t) ? b : a));
  const from = near(ROLL_SWELL.fromSeconds), landing = near(ROLL_SWELL.landingSeconds);
  if (landing.nextOnset === null) throw new Error('roll swell landing has no following stroke');
  const swellStart = from.onset - EXTRACT.preRollFrames, swellEnd = landing.nextOnset - EXTRACT.guardFrames;
  samples.push({
    name: ROLL_SWELL.name, articulation: 'roll-swell', layer: 1, rr: 0, source: rolls.id, onset: from.onset, start: swellStart, end: swellEnd,
    fadeIn: EXTRACT.fadeInFrames, fadeOut: msToFrames(ROLL_SWELL.fadeOutMs), tail: 'phrase', tuningRatio: ratioFor(rolls.id),
    landingSeconds: round((landing.onset - swellStart) / rolls.sampleRate, 6), measured: measured(landing),
  });
  articulations.push({
    name: 'roll-swell', source: rolls.id, open: true, strokes: 1, usable: 1, layerRule: 'one recorded phrase',
    description: `the recorded roll from ${round(from.onset / rolls.sampleRate, 2)} s: accelerando to ten strokes a second, crescendo into the accent at ${round(landing.onset / rolls.sampleRate, 2)} s and its ring; measured values are the landing accent's`,
    layers: [{ layer: 1, loudnessDb: [landing.loudnessDb, landing.loudnessDb], candidates: 1, samples: [ROLL_SWELL.name] }],
  });
  if (samples.length > 128) throw new Error(`bank needs ${samples.length} kit entries; a DaemonV12 kit holds at most 128`);
  return {
    schema: 'daemonv12.human-percussion-lab.bank-plan/1', instrument: analysis.instrument, referenceF0Hz, tuning,
    extract: EXTRACT, rules: RULES, layers: LAYERS, articulations, samples, decisions,
  };
}
