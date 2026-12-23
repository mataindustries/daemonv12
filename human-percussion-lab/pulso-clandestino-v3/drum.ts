/**
 * Compile the hand-drum parts of V3 with MEINL HAND DRUM 001 and freeze the video's window.
 *
 *   node drum.ts          reads drum-score.json (written by song.py), writes strokes.json
 *
 * Bars 53-60 come from locked-53-60.json, not from the compiler: those strokes are the ones the film is cut to.
 */
import { readFileSync, writeFileSync } from 'node:fs';
import { compile } from '../meinl-hand-drum-001/lib/instrument.ts';
const read = (f: string) => JSON.parse(readFileSync(new URL(f, import.meta.url), 'utf8'));
const score = read('./drum-score.json'), lock = read('./locked-53-60.json'), bank = read('../meinl-hand-drum-001/bank/bank.json');
const A = 52 * 4 * 960 - 60, B = 60 * 4 * 960 - 60;
const out: Record<string, unknown[]> = {};
for (const part of score.parts) {
  const r = compile({ title: part.id, bpm: 122, ...part.base, notes: part.notes }, bank);
  for (const w of r.warnings) console.log(part.id, w);
  const free = r.notes.map(n => ({ tick: n.tick, trigger: n.triggerTick, art: n.articulation, v: n.velocity, sample: n.sample, gain: n.gainDb, rate: n.rate, gate: n.gateTicks, release: n.releaseSeconds, by: n.dampedBy }));
  const locked = part.lock ? lock.parts[part.lock] : [];
  const near = (n: any) => locked.some((l: any) => Math.abs(l.tick - n.tick) < 60 && l.art === n.art); // bar 61's downbeat belongs to the lock
  out[part.id] = [...free.filter(n => (n.tick < A || n.tick >= B) && !near(n)), ...locked].sort((a: any, b: any) => a.tick - b.tick);
  console.log(part.id, out[part.id].length, 'strokes,', locked.length, 'locked');
}
writeFileSync(new URL('./strokes.json', import.meta.url), JSON.stringify(out).replaceAll('},{', '},\n{'));
