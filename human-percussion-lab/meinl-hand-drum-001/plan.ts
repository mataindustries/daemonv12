/**
 * Build the bank plan from the stroke analysis.
 *
 *   node human-percussion-lab/meinl-hand-drum-001/plan.ts [analysis/strokes.json] [bank-plan.json]
 *
 * Pure and deterministic: the same analysis always gives byte-identical JSON. Reads no audio.
 */
import { readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { ANALYSIS_PATH } from './analyze.ts';
import { buildPlan, type BankPlan } from './lib/plan.ts';
import { INSTRUMENT_DIR } from './lib/sources.ts';

export const PLAN_PATH = join(INSTRUMENT_DIR, 'bank-plan.json');

export function summarize(plan: BankPlan): string {
  const lines = [`reference f0 ${plan.referenceF0Hz} Hz; tuning ${JSON.stringify(plan.tuning)}`];
  for (const a of plan.articulations) {
    const layers = a.layers.map(l => `L${l.layer} ${l.loudnessDb[0].toFixed(1)}..${l.loudnessDb[1].toFixed(1)} (${l.samples.length}/${l.candidates})`).join('  ');
    lines.push(`${a.name.padEnd(11)} strokes ${String(a.strokes).padStart(3)} usable ${String(a.usable).padStart(3)}  ${layers}`);
  }
  const excluded = new Map<string, number>();
  for (const d of plan.decisions) for (const r of d.status === 'excluded' ? d.reasons : []) {
    const key = r.replace(/\s*\(.*\)|\s+at -?[\d.]+ dB|\s+after \d+ ms/g, '');
    excluded.set(key, (excluded.get(key) ?? 0) + 1);
  }
  lines.push(`samples ${plan.samples.length}; exclusion reasons: ${[...excluded].map(([k, v]) => `${k} x${v}`).join('; ')}`);
  return lines.join('\n');
}

if (import.meta.main) {
  const [input = ANALYSIS_PATH, out = PLAN_PATH] = process.argv.slice(2);
  const plan = buildPlan(JSON.parse(readFileSync(input, 'utf8')));
  writeFileSync(out, JSON.stringify(plan, null, 1) + '\n');
  console.log(summarize(plan));
  console.log(`-> ${out}`);
}
