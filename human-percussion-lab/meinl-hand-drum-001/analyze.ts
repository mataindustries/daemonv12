/**
 * Analyse the owner's MEINL recordings: verify custody, detect every stroke and measure it.
 *
 *   node human-percussion-lab/meinl-hand-drum-001/analyze.ts SOURCES_DIR [OUT.json]
 *
 * SOURCES_DIR holds byte-identical copies of the files in source-manifest.json. Writes analysis/strokes.json (or OUT)
 * with fixed precision so the file is deterministic and diffable. Reads nothing else and writes nothing else.
 */
import { mkdirSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { analyzeSource } from './lib/analysis.ts';
import { median } from './lib/dsp.ts';
import { INSTRUMENT_DIR, loadSourceManifest, readVerifiedSources } from './lib/sources.ts';

export const ANALYSIS_PATH = join(INSTRUMENT_DIR, 'analysis', 'strokes.json');

/** Round every non-integer number to 3 decimals, recursively, for stable JSON. */
export function fixed<T>(v: T): T {
  if (typeof v === 'number') return (Number.isInteger(v) ? v : Math.round(v * 1000) / 1000) as T;
  if (Array.isArray(v)) return v.map(fixed) as T;
  if (v && typeof v === 'object') return Object.fromEntries(Object.entries(v).map(([k, x]) => [k, fixed(x)])) as T;
  return v;
}

export function analyzeAll(dir: string) {
  const manifest = loadSourceManifest();
  const bytes = readVerifiedSources(dir, manifest);
  // The recordings share one chain (identical DC offset, matching noise spectra). Strokes are measured against the
  // median floor of the isolated-stroke recordings, so a dense file's continuous ring is not mistaken for noise.
  const first = manifest.sources.map(s => analyzeSource(s.id, bytes.get(s.id)!));
  const isolated = first.filter(a => ['center', 'edge', 'muted'].includes(a.id)).map(a => a.noiseFloorDb);
  const chainFloorDb = median(isolated);
  const analyses = manifest.sources.map(s => analyzeSource(s.id, bytes.get(s.id)!, chainFloorDb));
  return { schema: 'daemonv12.human-percussion-lab.stroke-analysis/1', instrument: manifest.instrument, chainFloorDb, sources: analyses };
}

if (import.meta.main) {
  const [dir, out = ANALYSIS_PATH] = process.argv.slice(2);
  if (!dir) { console.error('usage: node analyze.ts SOURCES_DIR [OUT.json]'); process.exit(2); }
  const result = analyzeAll(dir);
  mkdirSync(dirname(out), { recursive: true });
  writeFileSync(out, JSON.stringify(fixed(result), null, 1) + '\n');
  for (const a of result.sources) console.log(`${a.id.padEnd(10)} floor ${a.noiseFloorDb.toFixed(1)} dBFS  dc ${a.dc.pcm.toFixed(2)}  strokes ${a.strokes.length}`);
  console.log(`chain floor ${result.chainFloorDb.toFixed(1)} dBFS -> ${out}`);
}
