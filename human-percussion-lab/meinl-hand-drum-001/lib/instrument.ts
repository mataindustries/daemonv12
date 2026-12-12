/**
 * MEINL HAND DRUM 001 as a playable DaemonV12 instrument.
 *
 * A score of hand strokes compiles to one native `drumkit` track (DaemonV12 0.7 notes: pitch selects a sample;
 * velocity, playbackRate, gate and envelope do the rest). Everything a player's hands do that a one-shot sampler
 * does not is decided here, at compile time, deterministically:
 *
 *  - dynamics: velocity is a loudness target. 1.0 is the hardest recorded stroke of that articulation; every 0.1 less
 *    is `dynamicRangeDb / 10` dB softer (4 dB by default). The sample comes from the velocity layer that was recorded
 *    at that loudness, and is then trimmed to the exact target. Below the softest recording the softest strokes are
 *    attenuated; nothing above the hardest recording is invented.
 *  - round robin: within the layer, a seeded choice among the strokes recorded near that loudness, never the same
 *    sample twice in a row. Each articulation has its own stream, so editing one part does not reshuffle another.
 *  - the hand on the head: a new stroke on the head damps the ring of the previous ones (an open stroke over
 *    ~90 ms, a muted stroke over ~30 ms, the way a hand landing on a vibrating skin does). Knocks on the body do not
 *    damp the head. A note with a length is damped by the hand when it ends; `damp` silences everything.
 *  - rolls, flams, swells: expanded into strokes with alternating hands, accelerando and crescendo.
 *  - tuning: whole-instrument and per-note semitones through playbackRate; strokes recorded at another head tension
 *    (the ROLLS session) are corrected to the reference pitch.
 *
 * The output is ordinary DaemonV12 JSON: it can be read, edited and mixed with any other track.
 */
import type { BankArticulation, BankFile, BankSample } from './bank.ts';
import { hashSeed, mulberry32 } from './layers.ts';

export const SCORE_SCHEMA = 'daemonv12.meinl-hand-drum-001.score/1';
export const PPQ = 960;
const SAMPLE_RATE = 44100;

/** Articulations of the shell: their ring is not damped by strokes on the head. */
const SHELL = new Set(['body', 'body-ring']);
/** Strokes that leave the hand on the head: they damp quickly. */
const MUTING = new Set(['mute', 'mute-press']);
/** Strokes that touch the head (and therefore damp what rings on it). Body strokes do not. */
const HEAD_STROKES = new Set(['center', 'edge', 'edge-ring', 'mute', 'mute-press', 'slap', 'roll', 'roll-swell']);
export const ALIASES: Record<string, string> = { swell: 'roll-swell', tone: 'edge-ring', knock: 'body', press: 'mute-press', open: 'center' };

export const DAMPING_PRESETS = {
  /** a hand drummer's default: strokes on the head damp what rings on it */
  natural: { open: 0.09, mute: 0.03, ring: null as number | null },
  /** tighter hands and a capped ring: dry, articulate grooves */
  tight: { open: 0.04, mute: 0.015, ring: 0.6 as number | null },
  /** nothing is damped unless written (note lengths, `damp`): washes and drones */
  open: { open: null as number | null, mute: null as number | null, ring: null as number | null },
} as const;
export type DampingPreset = keyof typeof DAMPING_PRESETS;

export const DEFAULTS = {
  dynamicRangeDb: 40,
  /** track gain that lets a sample be raised to its exact target inside its layer */
  headroomDb: 6,
  /** round-robin pool: strokes recorded within this distance of the target loudness */
  poolWindowDb: 4,
  /** instrument level re the recorded level: room for in-layer trims and overlapping rings (the loudest strokes
   *  were recorded within 1-3 dB of full scale) */
  level: -8,
  /** a note with a length is released over this many seconds when the hand damps it */
  release: 0.07,
  dampRelease: 0.05,
  ringRelease: 0.15,
  /** flam grace note: this much softer than the main stroke */
  graceDropDb: 10,
  /** roll: beats between strokes, the weaker hand's drop and the hands' timing scatter */
  rollRate: 0.125,
  weakHandDb: 1.5,
  rollJitterMs: 2,
} as const;

export type NoteOptions = {
  /** roll: velocity at the end of the roll (crescendo/decrescendo) */
  to?: number;
  /** roll: beats between strokes at the start, and at the end (accelerando/ritardando) */
  rate?: number;
  rateTo?: number;
  /** roll: articulation of its strokes (default "roll") */
  stroke?: string;
  /** roll: alternate hands (weaker second hand, scattered timing); default true */
  hands?: boolean;
  /** flam: a grace stroke this many milliseconds before the note */
  flam?: number;
  flamStroke?: string;
  /** semitones for this note, added to the score's tune */
  tune?: number;
  /** seconds: release when the hand damps this note (or, on `damp`, everything) */
  release?: number;
  /** true: following strokes do not damp this note (only `damp` and its own length do) */
  ring?: boolean;
  /** seconds of attack softening (a brushed or pushed contact instead of a strike) */
  attack?: number;
  /** pin a sample (articulation showcases) or a velocity layer */
  sample?: string;
  layer?: number;
};
/** [beat, beats, articulation, velocity, options]: beat 0 is the start of the score; beats 0 lets the stroke ring. */
export type NoteTuple = [number, number, string, number, NoteOptions?];

export interface Part { at: number; repeat?: number; every?: number; notes: NoteTuple[] }

export interface Score {
  schema?: string;
  title: string;
  description?: string;
  bpm: number;
  beatsPerBar?: number;
  bars?: number;
  seed?: number;
  /** semitones for the whole drum (playbackRate); +-3 keeps the drum's character, the engine allows +-24 */
  tune?: number;
  /** dB re the recorded level (default -8; 0 = as played, which clips when strokes overlap). The track gain is
   *  level + the 6 dB headroom that lets a sample be trimmed up to its exact target. */
  level?: number;
  pan?: number;
  dynamicRangeDb?: number;
  humanize?: { timingMs?: number; velocity?: number };
  /** seconds of attack softening for every stroke */
  attack?: number;
  /** cap on how long any stroke rings (seconds) */
  ring?: number | null;
  damping?: DampingPreset;
  release?: number;
  effects?: unknown[];
  notes?: NoteTuple[];
  parts?: Part[];
}

export interface CompiledNote {
  tick: number;           // nominal (transient) tick
  triggerTick: number;    // where the sample starts (earlier by its pre-roll)
  articulation: string;
  velocity: number;       // musical velocity after humanizing
  sample: string;
  layer: number;
  targetDb: number;
  sampleDb: number;
  gainDb: number;
  shortfallDb: number;
  rate: number;
  gateTicks: number | null;
  releaseSeconds: number | null;
  dampedBy: string | null;
  engine: Record<string, unknown>;
}

export interface CompileResult {
  track: Record<string, unknown>;
  bars: number;
  notes: CompiledNote[];
  warnings: string[];
  stats: { strokes: number; perArticulation: Record<string, number>; samplesUsed: number; maxShortfallDb: number; seconds: number };
}

interface Stroke { beat: number; art: string; v: number; opts: NoteOptions; beats: number; order: number; dampEvent?: boolean }

const round = (v: number, d: number) => Math.round(v * 10 ** d) / 10 ** d;
const fail = (msg: string): never => { throw new Error(msg); };

export function formatPosition(tick: number, beatsPerBar: number): string {
  const barTicks = beatsPerBar * PPQ, remainder = tick % barTicks, offset = remainder % PPQ;
  return `${Math.floor(tick / barTicks) + 1}:${Math.floor(remainder / PPQ) + 1}${offset ? '+' + wholeFraction(offset) : ''}`;
}
function wholeFraction(ticks: number): string {
  let a = ticks, b = 4 * PPQ;
  while (b) [a, b] = [b, a % b];
  return `${ticks / a}/${(4 * PPQ) / a}`;
}
/** Gate as a whole-note fraction the engine accepts (numerator and denominator at most four digits). */
export function gateFraction(ticks: number): string {
  let t = Math.max(1, Math.round(ticks));
  if (Number(wholeFraction(t).split('/')[0]) > 9999) t = Math.max(16, Math.round(t / 16) * 16);
  return wholeFraction(t);
}

/** The articulation map of a bank, indexed for playing. */
export class Kit {
  readonly articulations = new Map<string, BankArticulation & { max: number; boundaries: number[] }>();
  readonly samples = new Map<string, BankSample>();
  readonly bank: BankFile;
  constructor(bank: BankFile) {
    this.bank = bank;
    for (const s of bank.samples) this.samples.set(s.name, s);
    for (const a of bank.articulations) {
      const boundaries = a.layers.slice(0, -1).map((l, i) => (l.loudnessDb[1] + a.layers[i + 1]!.loudnessDb[0]) / 2);
      this.articulations.set(a.name, { ...a, max: a.loudnessDb[1], boundaries });
    }
  }
  resolve(name: string): string {
    const art = ALIASES[name] ?? name;
    if (!this.articulations.has(art)) fail(`unknown articulation "${name}"; use one of ${[...this.articulations.keys(), 'damp'].join(', ')}`);
    return art;
  }
  layerFor(art: string, targetDb: number): number {
    const a = this.articulations.get(art)!;
    let k = 0;
    while (k < a.boundaries.length && targetDb >= a.boundaries[k]!) k++;
    return a.layers[k]!.layer;
  }
  /** Round-robin candidates for a target: the layer's strokes near the target, else the two nearest of the articulation. */
  pool(art: string, targetDb: number, layerNumber: number, windowDb: number): BankSample[] {
    const a = this.articulations.get(art)!;
    const layer = a.layers.find(l => l.layer === layerNumber)!;
    const inLayer = layer.samples.map(n => this.samples.get(n)!);
    const near = inLayer.filter(s => Math.abs(s.loudnessDb - targetDb) <= windowDb);
    if (near.length >= 2 || inLayer.length < 2 && a.layers.length === 1) return near.length ? near : inLayer;
    const all = a.layers.flatMap(l => l.samples.map(n => this.samples.get(n)!));
    return [...all].sort((x, y) => Math.abs(x.loudnessDb - targetDb) - Math.abs(y.loudnessDb - targetDb)
      || (x.layer === layerNumber ? -1 : 0) - (y.layer === layerNumber ? -1 : 0) || (x.name < y.name ? -1 : 1)).slice(0, 2);
  }
}

function expand(score: Score, kit: Kit, warnings: string[]): Stroke[] {
  const R = score.dynamicRangeDb ?? DEFAULTS.dynamicRangeDb;
  const raw: { beat: number; note: NoteTuple }[] = [];
  for (const n of score.notes ?? []) raw.push({ beat: n[0], note: n });
  for (const p of score.parts ?? []) {
    const repeat = p.repeat ?? 1, every = p.every ?? 0;
    if (repeat > 1 && !(every > 0)) fail(`part at beat ${p.at} repeats ${repeat} times but has no "every"`);
    for (let r = 0; r < repeat; r++) for (const n of p.notes) raw.push({ beat: p.at + r * every + n[0], note: n });
  }
  const strokes: Stroke[] = [];
  let order = 0;
  const push = (s: Omit<Stroke, 'order'>) => strokes.push({ ...s, order: order++ });
  for (const { beat, note } of raw) {
    const [, beats, name, v, opts = {}] = note;
    if (!Number.isFinite(beat) || beat < 0) fail(`note at beat ${beat}: beats start at 0`);
    if (!Number.isFinite(beats) || beats < 0) fail(`note at beat ${beat}: length must be 0 (let ring) or positive beats`);
    if (name === 'damp') { push({ beat, art: 'damp', v: 0, opts, beats: 0, dampEvent: true }); continue; }
    if (!(v > 0 && v <= 1)) fail(`note at beat ${beat}: velocity ${v} outside (0, 1]`);
    const art = kit.resolve(name);
    if (art === 'roll' && beats > 0) {
      const stroke = kit.resolve(opts.stroke ?? 'roll'), to = opts.to ?? v, rate = opts.rate ?? DEFAULTS.rollRate, rateTo = opts.rateTo ?? rate;
      if (!(to > 0 && to <= 1)) fail(`roll at beat ${beat}: "to" ${to} outside (0, 1]`);
      if (!(rate > 0 && rateTo > 0)) fail(`roll at beat ${beat}: rate must be positive beats`);
      const hands = opts.hands ?? true;
      const jitter = mulberry32(hashSeed(`${score.seed ?? 1}:roll:${beat}`));
      let t = 0, i = 0;
      while (t < beats - 1e-9) {
        const frac = t / beats;
        let vel = v + (to - v) * frac;
        if (hands && i % 2 === 1) vel -= DEFAULTS.weakHandDb / R;
        const ms = hands ? (jitter() + jitter() - 1) * DEFAULTS.rollJitterMs : 0;
        push({ beat: beat + t + (ms * score.bpm) / 60000, art: stroke, v: Math.max(0.01, Math.min(1, vel)), opts: { ...opts, sample: undefined, layer: undefined }, beats: 0 });
        t += rate * (rateTo / rate) ** frac;
        i++;
      }
      continue;
    }
    if (opts.flam) {
      const grace = kit.resolve(opts.flamStroke ?? art);
      push({ beat: Math.max(0, beat - (opts.flam * score.bpm) / 60000), art: grace, v: Math.max(0.01, v - DEFAULTS.graceDropDb / R), opts: { tune: opts.tune }, beats: 0 });
    }
    if (art === 'roll-swell' && beats > 0) warnings.push(`roll-swell at beat ${beat}: a swell plays its recorded length; its length is ignored`);
    push({ beat, art, v, opts, beats: art === 'roll-swell' ? 0 : beats });
  }
  return strokes;
}

/** Compile a score into a DaemonV12 drumkit track. `kitPath` is the project-relative path of the installed kit.json. */
export function compile(score: Score, bank: BankFile, o: { kitPath?: string; trackId?: string } = {}): CompileResult {
  if (score.schema && score.schema !== SCORE_SCHEMA) fail(`score schema ${score.schema} is not ${SCORE_SCHEMA}`);
  if (!(score.bpm >= 20 && score.bpm <= 300)) fail('bpm must be 20-300');
  const kit = new Kit(bank), warnings: string[] = [];
  const beatsPerBar = score.beatsPerBar ?? 4, tps = (PPQ * score.bpm) / 60;
  const R = score.dynamicRangeDb ?? DEFAULTS.dynamicRangeDb, H = DEFAULTS.headroomDb;
  const preset = DAMPING_PRESETS[score.damping ?? 'natural'] ?? fail(`damping must be ${Object.keys(DAMPING_PRESETS).join(', ')}`);
  const ringCap = score.ring !== undefined ? score.ring : preset.ring;
  const tune = score.tune ?? 0;
  if (Math.abs(tune) > 3) warnings.push(`tune ${tune} semitones: beyond +-3 the drum stops sounding like itself`);
  const seed = score.seed ?? 1;
  const strokes = expand(score, kit, warnings).sort((a, b) => a.beat - b.beat || a.order - b.order);

  // humanizing: triangular scatter of timing and velocity, one seeded stream in score order
  const hum = mulberry32(hashSeed(`${seed}:humanize`));
  const timingMs = score.humanize?.timingMs ?? 0, dv = score.humanize?.velocity ?? 0;
  const rr = new Map<string, () => number>(), last = new Map<string, string>();
  type Voice = CompiledNote & { kind: 'head' | 'shell' | 'damp'; ringFree: boolean; endTick: number; dampTick: number; explicitEnd: number | null; explicitRelease: number; attack: number; offsetSeconds: number };
  const notes: Voice[] = [];
  for (const s of strokes) {
    const jt = (hum() + hum() - 1) * timingMs, jv = (hum() + hum() - 1) * dv;
    const tick = Math.max(0, Math.round(s.beat * PPQ + (s.dampEvent ? 0 : (jt * tps) / 1000)));
    if (s.dampEvent) {
      notes.push({ tick, triggerTick: tick, articulation: 'damp', velocity: 0, sample: '', layer: 0, targetDb: 0, sampleDb: 0, gainDb: 0, shortfallDb: 0, rate: 1, gateTicks: null,
        releaseSeconds: s.opts.release ?? DEFAULTS.dampRelease, dampedBy: null, engine: {}, kind: 'damp', ringFree: false, endTick: tick, dampTick: tick, explicitEnd: null, explicitRelease: 0, attack: 0, offsetSeconds: 0 });
      continue;
    }
    const v = Math.max(0.01, Math.min(1, s.v + jv));
    const a = kit.articulations.get(s.art)!;
    const targetDb = a.max + R * (v - 1);
    let layer = s.opts.layer ?? kit.layerFor(s.art, targetDb);
    if (!a.layers.some(l => l.layer === layer)) fail(`${s.art} has no layer ${layer}`);
    let sample: BankSample;
    if (s.opts.sample) {
      sample = kit.samples.get(s.opts.sample) ?? fail(`unknown sample ${s.opts.sample}`);
      if (sample.articulation !== s.art) fail(`sample ${sample.name} is ${sample.articulation}, not ${s.art}`);
      layer = sample.layer;
    } else {
      let pool = s.opts.layer !== undefined ? a.layers.find(l => l.layer === layer)!.samples.map(n => kit.samples.get(n)!) : kit.pool(s.art, targetDb, layer, DEFAULTS.poolWindowDb);
      if (pool.length > 1) pool = pool.filter(p => p.name !== last.get(s.art));
      if (!rr.has(s.art)) rr.set(s.art, mulberry32(hashSeed(`${seed}:rr:${s.art}`)));
      sample = pool[Math.floor(rr.get(s.art)!() * pool.length)]!;
    }
    last.set(s.art, sample.name);
    const gainDb = targetDb - sample.loudnessDb, shortfallDb = Math.max(0, gainDb - H);
    const semis = tune + (s.opts.tune ?? 0);
    let rate = round(2 ** (semis / 12) * sample.tuningRatio, 6);
    if (rate < 0.25 || rate > 4) { warnings.push(`beat ${s.beat}: playbackRate ${rate} clamped to 0.25-4`); rate = Math.min(4, Math.max(0.25, rate)); }
    const onsetSeconds = sample.onsetFrame / SAMPLE_RATE / rate;
    const landing = sample.landingSeconds !== undefined ? sample.landingSeconds / rate : onsetSeconds;
    let triggerTick = tick - Math.round(landing * tps), offsetSeconds = 0, attack = s.opts.attack ?? score.attack ?? 0;
    if (triggerTick < 0) {
      // the sample would start before the score: read it from inside (skipping pre-roll, or the start of a swell)
      offsetSeconds = round(((-triggerTick) / tps) * rate, 6);
      triggerTick = 0;
      attack = Math.max(attack, s.art === 'roll-swell' ? 0.02 : 0.0002);
      if (s.art === 'roll-swell') warnings.push(`roll-swell landing at beat ${s.beat} starts before the score: its first ${offsetSeconds.toFixed(2)} s are skipped`);
    }
    const lengthTicks = Math.ceil(((sample.frames / SAMPLE_RATE - offsetSeconds) / rate) * tps);
    const explicitEnd = s.beats > 0 ? tick + Math.round(s.beats * PPQ) : null;
    notes.push({
      tick, triggerTick, articulation: s.art, velocity: round(v, 4), sample: sample.name, layer, targetDb: round(targetDb, 2), sampleDb: sample.loudnessDb,
      gainDb: round(gainDb, 2), shortfallDb: round(shortfallDb, 2), rate, gateTicks: null, releaseSeconds: null, dampedBy: null, engine: {},
      kind: SHELL.has(s.art) ? 'shell' : 'head', ringFree: !!s.opts.ring, endTick: triggerTick + lengthTicks,
      dampTick: Math.max(triggerTick, tick - Math.round((landing - onsetSeconds) * tps)), explicitEnd, explicitRelease: s.opts.release ?? score.release ?? DEFAULTS.release,
      attack, offsetSeconds,
    });
  }
  notes.sort((a, b) => a.tick - b.tick || a.triggerTick - b.triggerTick);

  // damping: each voice ends at the earliest of its own length, the ring cap, the next stroke that damps it, a damp
  const voices = notes.filter(n => n.kind !== 'damp');
  for (const n of voices) {
    const ends: { tick: number; release: number; by: string }[] = [];
    if (n.explicitEnd !== null) ends.push({ tick: n.explicitEnd, release: n.explicitRelease, by: 'length' });
    if (ringCap !== null && ringCap !== undefined) ends.push({ tick: n.tick + Math.round(ringCap * tps), release: DEFAULTS.ringRelease, by: 'ring cap' });
    // a stroke damps this voice when its hand lands after this voice's own stroke (a swell lands on its last accent)
    for (const m of notes) {
      if (m === n || m.dampTick <= n.tick) continue;
      if (m.kind === 'damp') { ends.push({ tick: m.dampTick, release: m.releaseSeconds!, by: 'damp' }); continue; }
      if (n.ringFree || n.kind === 'shell' || !HEAD_STROKES.has(m.articulation)) continue;
      const release = MUTING.has(m.articulation) ? preset.mute : preset.open;
      if (release !== null) ends.push({ tick: m.dampTick, release, by: m.articulation });
    }
    const first = ends.sort((a, b) => a.tick - b.tick || a.release - b.release)[0];
    if (first && first.tick < n.endTick) {
      n.gateTicks = Math.max(1, first.tick - n.triggerTick);
      n.releaseSeconds = first.release;
      n.dampedBy = first.by;
    }
    const attack = n.attack;
    n.engine = {
      start: formatPosition(n.triggerTick, beatsPerBar), pitch: n.sample, velocity: round(Math.min(1, Math.max(1e-6, 10 ** ((n.gainDb - n.shortfallDb - H) / 20))), 6),
      ...(n.rate !== 1 ? { playbackRate: n.rate } : {}),
      ...(n.offsetSeconds > 0 ? { offsetSeconds: n.offsetSeconds } : {}),
      ...(n.gateTicks !== null ? { gate: gateFraction(n.gateTicks), envelope: { attackSeconds: round(attack, 6), releaseSeconds: round(n.releaseSeconds!, 6) } }
        : attack > 0 ? { envelope: { attackSeconds: round(attack, 6), releaseSeconds: 0 } } : {}),
    };
  }
  // roll strokes were recorded inside rolls and stop where the next stroke began: alone, their ring stops short
  const headTicks = voices.filter(n => n.kind === 'head').map(n => n.tick);
  let shortRolls = 0;
  for (const n of voices) {
    if (n.articulation !== 'roll' || n.gateTicks !== null) continue;
    const next = Math.min(...headTicks.filter(t => t > n.tick));
    if (next - n.endTick > Math.round(0.05 * tps)) shortRolls++;
  }
  if (shortRolls) warnings.push(`${shortRolls} roll stroke(s) are followed by more silence than their recording holds (0.07-0.30 s), so their ring stops short: roll strokes suit rolls and fast figures; single strokes sound better as center or edge`);
  const lastTick = Math.max(0, ...voices.map(n => n.triggerTick));
  const bars = Math.max(score.bars ?? 0, Math.floor(lastTick / (beatsPerBar * PPQ)) + 1);
  const level = score.level ?? DEFAULTS.level, gainDb = round(H + level, 2);
  if (gainDb > 12) fail(`level ${level} dB: the track gain (level + ${H} dB headroom) may not exceed +12 dB`);
  const perArticulation: Record<string, number> = {};
  for (const n of voices) perArticulation[n.articulation] = (perArticulation[n.articulation] ?? 0) + 1;
  const maxShortfall = Math.max(0, ...voices.map(n => n.shortfallDb));
  if (maxShortfall > 0.5) warnings.push(`some strokes are up to ${maxShortfall.toFixed(1)} dB under their target (no louder recording in reach)`);
  const track = {
    id: o.trackId ?? 'hand-drum',
    description: `MEINL HAND DRUM 001 (${voices.length} strokes): the owner's recorded hand drum, ${bank.articulations.length} articulations, velocity layers and round robin from the recorded dynamics.`,
    instrument: { type: 'drumkit', kit: o.kitPath ?? 'assets/meinl-hand-drum-001/kit.json' },
    mix: { gainDb, pan: score.pan ?? 0 },
    ...(score.effects?.length ? { effects: score.effects } : {}),
    clips: [{ bar: 1, pattern: 'performance' }],
    patterns: [{ id: 'performance', bars, notes: voices.map(n => n.engine) }],
  };
  const lastEnd = Math.max(0, ...voices.map(n => (n.gateTicks !== null ? n.triggerTick + n.gateTicks + Math.round((n.releaseSeconds ?? 0) * tps) : n.endTick)));
  return {
    track, bars, warnings,
    notes: voices.map(({ kind: _k, ringFree: _r, endTick: _e, dampTick: _d, explicitEnd: _x, explicitRelease: _y, attack: _a, offsetSeconds: _o, ...n }) => n),
    stats: { strokes: voices.length, perArticulation, samplesUsed: new Set(voices.map(n => n.sample)).size, maxShortfallDb: maxShortfall, seconds: round(lastEnd / tps, 3) },
  };
}

/** A complete single-instrument DaemonV12 project for a score. */
export function projectFor(score: Score, bank: BankFile, extra: { master?: Record<string, unknown>; kitPath?: string } = {}) {
  const compiled = compile(score, bank, { kitPath: extra.kitPath });
  const project = {
    formatVersion: 1, title: score.title, ...(score.description ? { description: score.description } : {}),
    bpm: score.bpm, timeSignature: `${score.beatsPerBar ?? 4}/4`, bars: compiled.bars, seed: score.seed ?? 1,
    render: { tail: 'auto' }, ...(extra.master ? { master: extra.master } : {}), tracks: [compiled.track],
  };
  return { project, compiled };
}
