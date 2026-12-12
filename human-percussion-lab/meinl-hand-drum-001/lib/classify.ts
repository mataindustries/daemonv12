/**
 * Stroke classification: which articulation a measured stroke belongs to, and whether it is usable as a sample.
 *
 * Every rule is a threshold on a measured feature (see features.ts), chosen where the recordings show a natural break.
 * Nothing here listens or guesses; every exclusion carries its reason so the decision can be audited stroke by stroke.
 */
import type { Stroke } from './analysis.ts';

export const ARTICULATIONS = [
  'center', 'edge', 'edge-ring', 'mute', 'mute-press', 'slap', 'body', 'body-open', 'body-ring', 'roll',
] as const;
export type Articulation = (typeof ARTICULATIONS)[number];

export interface ArticulationInfo {
  source: string;
  /** what the stroke is, in measured terms */
  description: string;
  /** an open stroke rings freely; its sample needs a long tail. Short strokes decay within ~300 ms. */
  open: boolean;
  /** previous ring allowed under the attack (dB re the stroke's first 50 ms) */
  maxMaskingDb: number;
}

export const ARTICULATION_INFO: Record<Articulation, ArticulationInfo> = {
  center: { source: 'center', open: true, maxMaskingDb: -18, description: 'open stroke in the middle of the head: the 123 Hz fundamental dominates, dark attack, rings 0.6-1.5 s' },
  edge: { source: 'edge', open: true, maxMaskingDb: -18, description: 'open stroke near the edge, fundamental-dominant ring, a little brighter than center' },
  'edge-ring': { source: 'edge', open: true, maxMaskingDb: -18, description: 'edge stroke whose ring is dominated by the 452-482 Hz overtone instead of the fundamental (tone > fundamental)' },
  mute: { source: 'muted', open: false, maxMaskingDb: -18, description: 'stroke with the hand left on the head: short thud, decays in 100-300 ms, pitch 125-129 Hz' },
  'mute-press': { source: 'muted', open: false, maxMaskingDb: -18, description: 'muted stroke pressed harder: the head tension and pitch rise to 133-140 Hz' },
  slap: { source: 'slap', open: true, maxMaskingDb: -12, description: 'slap: bright crack over the head ring; recorded in fast patterns, so most rings are shortened by the next slap' },
  body: { source: 'body', open: false, maxMaskingDb: -18, description: 'bright knock from the BODY recording (energy above 2 kHz, attack centroid over 1 kHz), dry: falls 20 dB within 80 ms' },
  'body-open': { source: 'body', open: true, maxMaskingDb: -18, description: 'bright knock from the BODY recording that leaves the head ringing at its 123 Hz fundamental (20 dB decay takes over 80 ms)' },
  'body-ring': { source: 'body', open: true, maxMaskingDb: -18, description: 'dark stroke from the BODY recording (attack centroid under 1 kHz) whose ring is dominated by the 467 Hz mode, not the fundamental' },
  roll: { source: 'rolls', open: false, maxMaskingDb: -12, description: 'single finger stroke from the recorded roll: light, fundamental-dominant; recorded with the head tuned to 115 Hz' },
};

/** Measured breaks used by the rules (see the source tables in analysis/strokes.json). */
export const RULES = {
  /** a stroke must excite the drumhead band: 80-1000 Hz gain across the onset (head strokes only) */
  minLowGainDb: 10,
  /** the head's fundamental must be where the drum is: anything else is handling noise or a non-drum event */
  f0RangeHz: [108, 150] as const,
  /** quietest usable peak: about 29 dB above the chain's noise floor */
  minPeakDbfs: -40,
  /** mute-press: muted strokes whose pitch rose above the mute cluster (125-129 Hz) */
  pressedMuteHz: 130.5,
  /** body knocks: bright attack */
  brightHighRatioDb: -10, brightCentroidHz: 1000,
  /** body rings: dark attack, overtone-dominant ring */
  darkHighRatioDb: -14,
  /** body knock that keeps ringing: 20 dB decay slower than this */
  dryDecay20Ms: 80,
  /** open articulations: the next stroke may cut the ring only once it has fallen this far */
  maxOpenCutDb: -20,
  /** an open stroke whose ring met the floor sooner than this did not ring (a touch, not a stroke) */
  minOpenRingMs: 150,
  /** short articulations: the next stroke may cut the decay only once it has fallen this far ... */
  maxShortCutDb: -12,
  /** ... and must leave at least this much room */
  minShortGapMs: 60,
  /** a stroke this much softer or louder than every other usable stroke of its articulation is not part of its played range */
  isolatedGapDb: 12,
  /** a second contact inside the sample (a secondary onset) that adds energy to the ring - the 50 ms after it louder
   *  than the 20 ms before it, i.e. its masking below this - is a second stroke: the sample would hold two strokes.
   *  Fainter contacts (a fingertip tick inside a decaying ring) are kept as part of the recording; they rank lower. */
  maxContactMaskingDb: 0,
} as const;

export type TailClass = 'complete' | 'long' | 'shortened' | 'choked';
export function tailClass(s: Stroke): TailClass {
  const cut = s.truncatedByNextDb;
  if (cut === null || cut <= -40) return 'complete';
  if (cut <= -30) return 'long';
  if (cut <= RULES.maxOpenCutDb) return 'shortened';
  return 'choked';
}

export const toneDominanceDb = (s: Stroke) => s.toneDb - s.fundamentalDb;

/** The articulation a stroke from `source` belongs to, or null when it falls between the measured families. */
export function articulationOf(source: string, s: Stroke): Articulation | null {
  switch (source) {
    case 'center': return 'center';
    case 'edge': return toneDominanceDb(s) > 0 ? 'edge-ring' : 'edge';
    case 'muted': return s.fundamentalHz > RULES.pressedMuteHz ? 'mute-press' : 'mute';
    case 'slap': return 'slap';
    case 'body': {
      if (s.highRatioDb > RULES.brightHighRatioDb && s.transientCentroidHz > RULES.brightCentroidHz) {
        return s.decay20Ms !== null && s.decay20Ms <= RULES.dryDecay20Ms ? 'body' : 'body-open';
      }
      if (s.highRatioDb <= RULES.darkHighRatioDb && toneDominanceDb(s) > 0) return 'body-ring';
      return null;
    }
    case 'rolls': return 'roll';
    default: return null;
  }
}

/** Every reason the stroke cannot be a sample of `art` (empty: usable). */
export function exclusionReasons(art: Articulation, s: Stroke): string[] {
  const info = ARTICULATION_INFO[art], out: string[] = [];
  if (s.clipped > 0) out.push(`clipped (${s.clipped} samples at full scale)`);
  if (s.peakDbfs < RULES.minPeakDbfs) out.push(`faint (peak ${s.peakDbfs.toFixed(1)} dBFS)`);
  if (s.fundamentalHz < RULES.f0RangeHz[0] || s.fundamentalHz > RULES.f0RangeHz[1]) out.push(`not the drum (strongest low peak ${s.fundamentalHz.toFixed(1)} Hz)`);
  const head = !['body', 'body-open', 'body-ring', 'roll'].includes(art);
  if (head && s.lowGainDb < RULES.minLowGainDb) out.push(`does not excite the head (low-band gain ${s.lowGainDb.toFixed(1)} dB)`);
  if (s.maskingDb > info.maxMaskingDb) out.push(`masked by the previous ring (${s.maskingDb.toFixed(1)} dB)`);
  if (info.open && tailClass(s) === 'choked') out.push(`ring cut by the next stroke at ${s.truncatedByNextDb!.toFixed(1)} dB`);
  if (info.open && s.truncatedByNextDb === null && s.naturalEndMs < RULES.minOpenRingMs) out.push(`no ring (met the floor after ${s.naturalEndMs.toFixed(0)} ms)`);
  if (!info.open && s.truncatedByNextDb !== null && s.truncatedByNextDb > RULES.maxShortCutDb) out.push(`decay cut by the next stroke at ${s.truncatedByNextDb.toFixed(1)} dB`);
  if (!info.open && s.gapMs !== null && s.gapMs < RULES.minShortGapMs) out.push(`next stroke after ${s.gapMs.toFixed(0)} ms`);
  return out;
}
