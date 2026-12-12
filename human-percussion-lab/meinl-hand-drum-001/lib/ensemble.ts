/**
 * Ensembles: several hand-drum parts (one physical drum, retuned and placed per part) plus any native DaemonV12
 * tracks, compiled into one project. Every drum part is an ordinary score without its own tempo; each becomes one
 * drumkit track. Native tracks pass through untouched, with the asset folders they need copied into the project.
 */
import { compile, SCORE_SCHEMA, type CompileResult, type Score } from './instrument.ts';
import type { BankFile } from './bank.ts';
import { hashSeed } from './layers.ts';

export const ENSEMBLE_SCHEMA = 'daemonv12.meinl-hand-drum-001.ensemble/1';

export type DrumPart = Omit<Score, 'title' | 'bpm' | 'beatsPerBar' | 'schema'> & { id: string; description?: string };
export interface Ensemble {
  schema: typeof ENSEMBLE_SCHEMA;
  title: string;
  description?: string;
  bpm: number;
  beatsPerBar?: number;
  key?: string;
  seed?: number;
  bars?: number;
  master?: Record<string, unknown>;
  render?: Record<string, unknown>;
  drums: DrumPart[];
  /** native DaemonV12 tracks (other instruments), copied as written */
  tracks?: Record<string, unknown>[];
  /** repository folders the native tracks need, copied into the project: { from: 'packs/...', to: 'assets/...' } */
  assets?: { from: string; to: string }[];
}

export const isEnsemble = (x: { schema?: string }): x is Ensemble => x.schema === ENSEMBLE_SCHEMA;

export function ensembleProject(e: Ensemble, bank: BankFile, kitPath = 'assets/meinl-hand-drum-001/kit.json') {
  if (!e.drums?.length) throw new Error('an ensemble needs at least one drum part');
  const ids = new Set<string>();
  const parts: { id: string; compiled: CompileResult }[] = [];
  for (const d of e.drums) {
    if (ids.has(d.id)) throw new Error(`duplicate part id ${d.id}`);
    ids.add(d.id);
    const { id, description, ...rest } = d;
    const score: Score = { ...rest, schema: SCORE_SCHEMA, title: `${e.title}: ${id}`, bpm: e.bpm, beatsPerBar: e.beatsPerBar ?? 4, seed: d.seed ?? hashSeed(`${e.seed ?? 1}:${id}`) };
    const compiled = compile(score, bank, { kitPath, trackId: id });
    if (description) compiled.track.description = `${description} ${compiled.track.description as string}`;
    parts.push({ id, compiled });
  }
  for (const t of e.tracks ?? []) {
    const id = String(t.id);
    if (ids.has(id)) throw new Error(`duplicate track id ${id}`);
    ids.add(id);
  }
  const bars = Math.max(e.bars ?? 0, ...parts.map(p => p.compiled.bars));
  for (const p of parts) (p.compiled.track.patterns as { bars: number }[])[0]!.bars = bars;
  const project = {
    formatVersion: 1, title: e.title, ...(e.description ? { description: e.description } : {}),
    bpm: e.bpm, timeSignature: `${e.beatsPerBar ?? 4}/4`, ...(e.key ? { key: e.key } : {}), bars, seed: e.seed ?? 1,
    render: e.render ?? { tail: 'auto' }, ...(e.master ? { master: e.master } : {}),
    tracks: [...parts.map(p => p.compiled.track), ...(e.tracks ?? [])],
  };
  if (project.tracks.length > 15) throw new Error(`${project.tracks.length} tracks; DaemonV12 renders at most 15`);
  return { project, parts };
}
