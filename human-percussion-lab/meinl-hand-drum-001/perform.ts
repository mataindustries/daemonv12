/**
 * Play a hand-drum score on MEINL HAND DRUM 001.
 *
 *   node human-percussion-lab/meinl-hand-drum-001/perform.ts SCORE.json OUT_DIR [--render] [--format wav,mp3]
 *
 * Writes OUT_DIR/project.json (a plain DaemonV12 project), OUT_DIR/report.json (every stroke: sample, layer, target
 * loudness, gain, rate, damping) and installs the bank as OUT_DIR/assets/meinl-hand-drum-001/ (copies, never
 * links: DaemonV12 refuses assets that escape the project). With --render it runs the DaemonV12 renderer into
 * OUT_DIR/render. The bank WAVs must have been cut first with build-bank.ts.
 */
import { spawnSync } from 'node:child_process';
import { copyFileSync, cpSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { loadBank, verifyBankFiles, type BankFile } from './lib/bank.ts';
import { projectFor, type Score } from './lib/instrument.ts';
import { ensembleProject, isEnsemble, type Ensemble } from './lib/ensemble.ts';
import { BANK_DIR } from './build-bank.ts';

export const KIT_ASSET_DIR = 'assets/meinl-hand-drum-001';
export const REPO_ROOT = fileURLToPath(new URL('../..', import.meta.url));

/** Copy the bank's kit and WAVs into a project directory. Throws if any WAV is missing or differs from bank.json. */
export function installBank(projectDir: string, bankDir = BANK_DIR): BankFile {
  const bank = loadBank(bankDir);
  const check = verifyBankFiles(bankDir, bank);
  if (check.missing.length || check.mismatched.length) {
    throw new Error(`bank WAVs not ready (${check.missing.length} missing, ${check.mismatched.length} differ). Cut them first:\n` +
      '  node human-percussion-lab/meinl-hand-drum-001/build-bank.ts SOURCES_DIR');
  }
  const target = join(projectDir, KIT_ASSET_DIR);
  mkdirSync(join(target, 'samples'), { recursive: true });
  copyFileSync(join(bankDir, 'kit.json'), join(target, 'kit.json'));
  for (const s of bank.samples) copyFileSync(join(bankDir, s.file), join(target, s.file));
  return bank;
}

/** Compile a score or an ensemble into `out` (bank and any extra assets installed). */
export function prepare(input: Score | Ensemble, out: string) {
  const bank = installBank(out);
  if (isEnsemble(input)) {
    for (const a of input.assets ?? []) {
      if (!a.to.startsWith('assets/') || a.to.includes('..') || a.from.includes('..')) throw new Error(`asset copy ${a.from} -> ${a.to}: "to" must stay under assets/`);
      cpSync(join(REPO_ROOT, a.from), join(out, a.to), { recursive: true, dereference: true });
    }
    const { project, parts } = ensembleProject(input, bank);
    return { project, report: { parts: parts.map(p => ({ id: p.id, stats: p.compiled.stats, warnings: p.compiled.warnings, notes: p.compiled.notes })) } };
  }
  const { project, compiled } = projectFor(input, bank);
  return { project, report: { parts: [{ id: 'hand-drum', stats: compiled.stats, warnings: compiled.warnings, notes: compiled.notes }] } };
}

export function render(projectPath: string, outDir: string, format = 'wav,mp3'): void {
  const r = spawnSync(process.execPath, [join(REPO_ROOT, 'bin/daemonv12.js'), 'render', projectPath, '--out-dir', outDir, '--format', format, '--json'], { encoding: 'utf8' });
  if (r.status !== 0) throw new Error(`render failed (${r.status}):\n${r.stdout}\n${r.stderr}`);
}

if (import.meta.main) {
  const args = process.argv.slice(2);
  const positional = args.filter((a, i) => !a.startsWith('--') && args[i - 1] !== '--format');
  const [scorePath, outDir] = positional;
  if (!scorePath || !outDir) { console.error('usage: node perform.ts SCORE.json OUT_DIR [--render] [--format wav,mp3]'); process.exit(2); }
  const out = resolve(outDir);
  mkdirSync(out, { recursive: true });
  const { project, report } = prepare(JSON.parse(readFileSync(scorePath, 'utf8')), out);
  writeFileSync(join(out, 'project.json'), JSON.stringify(project, null, 1) + '\n');
  writeFileSync(join(out, 'report.json'), JSON.stringify(report, null, 1) + '\n');
  for (const p of report.parts) {
    for (const w of p.warnings) console.warn(`warning (${p.id}): ${w}`);
    console.log(`${p.id}: ${p.stats.strokes} strokes, ${p.stats.samplesUsed} samples, ${p.stats.seconds} s`);
  }
  console.log(`-> ${join(out, 'project.json')}`);
  if (args.includes('--render')) {
    const format = args[args.indexOf('--format') + 1] && args.includes('--format') ? args[args.indexOf('--format') + 1]! : 'wav,mp3';
    render(join(out, 'project.json'), join(out, 'render'), format);
    console.log(`rendered -> ${join(out, 'render')}`);
  }
}
