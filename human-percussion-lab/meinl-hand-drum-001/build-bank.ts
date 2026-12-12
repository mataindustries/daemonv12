/**
 * Cut the sample bank from the owner's recordings.
 *
 *   node human-percussion-lab/meinl-hand-drum-001/build-bank.ts SOURCES_DIR [--check]
 *
 * Verifies every source against source-manifest.json, cuts the samples listed in bank-plan.json and writes
 * bank/samples/*.wav (local only, git-ignored), bank/kit.json and bank/bank.json. With --check it writes nothing and
 * fails unless the cut WAVs match the hashes already recorded in bank/bank.json.
 */
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { buildBank, loadBank, BANK_DIR_NAME } from './lib/bank.ts';
import type { BankPlan } from './lib/plan.ts';
import { INSTRUMENT_DIR, readVerifiedSources } from './lib/sources.ts';
import { PLAN_PATH } from './plan.ts';

export const BANK_DIR = join(INSTRUMENT_DIR, BANK_DIR_NAME);

if (import.meta.main) {
  const args = process.argv.slice(2), check = args.includes('--check'), dir = args.find(a => !a.startsWith('--'));
  if (!dir) { console.error('usage: node build-bank.ts SOURCES_DIR [--check]'); process.exit(2); }
  const plan: BankPlan = JSON.parse(readFileSync(PLAN_PATH, 'utf8'));
  const sources = readVerifiedSources(dir);
  const { kit, bank, files } = buildBank(plan, sources);
  if (check) {
    const recorded = loadBank(BANK_DIR);
    const bad = bank.samples.filter((s, i) => recorded.samples[i]?.sha256 !== s.sha256).map(s => s.name);
    if (bad.length || recorded.fingerprint !== bank.fingerprint) { console.error(`bank differs from bank.json: ${bad.join(', ') || 'fingerprint'}`); process.exit(1); }
    console.log(`bank matches bank.json: ${bank.samples.length} samples, fingerprint ${bank.fingerprint}`);
  } else {
    for (const [file, bytes] of files) { const path = join(BANK_DIR, file); mkdirSync(dirname(path), { recursive: true }); writeFileSync(path, bytes); }
    writeFileSync(join(BANK_DIR, 'kit.json'), JSON.stringify(kit, null, 1) + '\n');
    writeFileSync(join(BANK_DIR, 'bank.json'), JSON.stringify(bank, null, 1) + '\n');
    const seconds = bank.samples.reduce((t, s) => t + s.frames, 0) / bank.sampleRate;
    console.log(`${bank.samples.length} samples, ${seconds.toFixed(1)} s of audio -> ${BANK_DIR}`);
    console.log(`fingerprint ${bank.fingerprint}`);
  }
}
