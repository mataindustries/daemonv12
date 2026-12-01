/**
 * CUMBIA DEL AIRE · rack bridge.
 * Renders a Signature Rack score with the Timbre Lab instruments registered, in process, and writes each part's raw
 * Float64 performance (no gain, pan, room or master) as a 32-bit float stereo WAV at the rack rate (44.1 kHz).
 * The rack and the lab are imported unchanged; nothing is written outside OUT_DIR.
 *
 *   node production/cumbia-del-aire/rack-bridge.ts SCORE.json OUT_DIR
 */
import { mkdirSync, readFileSync, writeFileSync, existsSync } from 'node:fs';
import { join, resolve } from 'node:path';
const { rack } = await import('../../timbre-lab/index.ts');
const { normalizeScore } = await import('../../studio-001/rack/score.ts');
const { renderScore } = await import('../../studio-001/rack/render.ts');
const { RATE } = await import('../../studio-001/rack/curves.ts');
void rack;

function f32wav(l: Float64Array, r: Float64Array): Buffer {
  const n = l.length, b = Buffer.alloc(58 + n * 8);
  b.write('RIFF', 0); b.writeUInt32LE(50 + n * 8, 4); b.write('WAVE', 8);
  b.write('fmt ', 12); b.writeUInt32LE(18, 16); b.writeUInt16LE(3, 20); b.writeUInt16LE(2, 22);
  b.writeUInt32LE(RATE, 24); b.writeUInt32LE(RATE * 8, 28); b.writeUInt16LE(8, 32); b.writeUInt16LE(32, 34); b.writeUInt16LE(0, 36);
  b.write('data', 38); b.writeUInt32LE(n * 8, 42);
  for (let i = 0; i < n; i++) { b.writeFloatLE(l[i]!, 46 + i * 8); b.writeFloatLE(r[i]!, 50 + i * 8); }
  return b.subarray(0, 46 + n * 8);
}
const [scoreFile, outDir] = process.argv.slice(2);
if (!scoreFile || !outDir) { console.error('usage: rack-bridge.ts SCORE.json OUT_DIR'); process.exit(2); }
const score = normalizeScore(JSON.parse(readFileSync(scoreFile, 'utf8')));
const out = resolve(outDir); if (!existsSync(out)) mkdirSync(out, { recursive: true });
const rendered = await renderScore(score, m => console.error(m));
for (const rp of rendered.parts) writeFileSync(join(out, `${rp.part.id}.f32.wav`), f32wav(rp.audio[0], rp.audio[1]));
console.log(JSON.stringify({ rate: RATE, frames: rendered.frames, parts: rendered.parts.map(p => ({ id: p.part.id, instrument: p.part.instrument.id, version: p.part.instrument.version, notes: p.part.perf.notes.length })) }));
