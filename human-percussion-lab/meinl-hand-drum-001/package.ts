/**
 * MEINL HAND DRUM 001 releases: the frozen record and the importable package.
 *
 *   node human-percussion-lab/meinl-hand-drum-001/package.ts check              verify this checkout and its bank WAVs
 *   node human-percussion-lab/meinl-hand-drum-001/package.ts verify PACKAGE.zip verify a package before unzipping it
 *   node human-percussion-lab/meinl-hand-drum-001/package.ts zip OUT_DIR        write the package (needs the bank WAVs)
 *   node human-percussion-lab/meinl-hand-drum-001/package.ts release VERSION DATE   cut a new version (rewrites release.json)
 *
 * release.json pins the SHA-256 of every file of the instrument (code, data, docs, demos, its test) and bank/bank.json
 * pins every WAV. The package meinl-hand-drum-001-vVERSION.zip holds the frozen files and the bank WAVs at their
 * repository paths: unzipped at the root of a DaemonV12 checkout it installs a playable instrument, no rebuild needed.
 * The zip is deterministic (stored entries in path order, fixed timestamps): one release gives one byte sequence.
 */
import { existsSync, mkdirSync, readdirSync, readFileSync, statSync, writeFileSync } from 'node:fs';
import { join, sep } from 'node:path';
import { crc32 } from 'node:zlib';
import { loadBank, sha256, verifyBankFiles, type BankFile } from './lib/bank.ts';
import { INSTRUMENT_DIR } from './lib/sources.ts';

export const RELEASE_PATH = join(INSTRUMENT_DIR, 'release.json');
const ROOT = join(INSTRUMENT_DIR, '..', '..');
const PREFIX = 'human-percussion-lab/meinl-hand-drum-001/';
/** Files of the instrument outside its own folder. */
const EXTRA = ['human-percussion-lab/README.md', 'tests/meinl-hand-drum.test.ts'];
/** Local-only paths: audio cut from the private recordings, scratch output, and the record itself. */
const localOnly = (rel: string) => rel === 'release.json' || rel.startsWith('bank/samples/') || rel.startsWith('work/') || /\.(wav|mp3)$/i.test(rel);

export interface Release {
  schema: 'daemonv12.human-percussion-lab.release/1';
  instrument: string;
  title: string;
  version: string;
  status: 'frozen';
  frozenOn: string;
  approvedBy: string;
  requires: { daemonv12: string; node: string };
  formats: { score: string; ensemble: string; bank: string };
  bank: { fingerprint: string; samples: number; articulations: number; seconds: number; sampleRate: number };
  package: string;
  /** repository path -> SHA-256 of every frozen file */
  files: Record<string, string>;
}

export const loadRelease = (): Release => JSON.parse(readFileSync(RELEASE_PATH, 'utf8'));
export const packageName = (r: Pick<Release, 'instrument' | 'version'>) => `${r.instrument}-v${r.version}.zip`;

/** Every file of the instrument in this checkout, as repository paths (local-only audio excluded). */
export function instrumentFiles(): string[] {
  const own = readdirSync(INSTRUMENT_DIR, { recursive: true, encoding: 'utf8' })
    .map(f => f.split(sep).join('/'))
    .filter(f => !localOnly(f) && statSync(join(INSTRUMENT_DIR, f)).isFile())
    .map(f => PREFIX + f);
  return [...own, ...EXTRA.filter(f => existsSync(join(ROOT, f)))].sort();
}

/** Problems with this checkout against a release: changed, missing or unlisted files (empty: intact). */
export function checkRelease(release: Release = loadRelease()): string[] {
  const problems: string[] = [];
  for (const [file, hash] of Object.entries(release.files)) {
    const path = join(ROOT, file);
    if (!existsSync(path)) problems.push(`${file}: missing`);
    else if (sha256(readFileSync(path)) !== hash) problems.push(`${file}: differs from release ${release.version}`);
  }
  for (const file of instrumentFiles()) if (!(file in release.files)) problems.push(`${file}: not part of release ${release.version}`);
  return problems;
}

// ---- stored (uncompressed) zip: the format every unzip tool reads, with nothing that varies between machines ----

const DOS_DATE = (1 << 5) | 1; // 1980-01-01, 00:00
const UTF8 = 0x0800;

export function storeZip(entries: { name: string; data: Buffer }[]): Buffer {
  const parts: Buffer[] = [], central: Buffer[] = [];
  let offset = 0;
  for (const e of entries) {
    const name = Buffer.from(e.name, 'utf8'), crc = crc32(e.data) >>> 0, size = e.data.length;
    const local = Buffer.alloc(30);
    local.writeUInt32LE(0x04034b50, 0); local.writeUInt16LE(20, 4); local.writeUInt16LE(UTF8, 6); local.writeUInt16LE(0, 8);
    local.writeUInt16LE(0, 10); local.writeUInt16LE(DOS_DATE, 12); local.writeUInt32LE(crc, 14);
    local.writeUInt32LE(size, 18); local.writeUInt32LE(size, 22); local.writeUInt16LE(name.length, 26); local.writeUInt16LE(0, 28);
    const dir = Buffer.alloc(46);
    dir.writeUInt32LE(0x02014b50, 0); dir.writeUInt16LE(0x0314, 4); dir.writeUInt16LE(20, 6); dir.writeUInt16LE(UTF8, 8); dir.writeUInt16LE(0, 10);
    dir.writeUInt16LE(0, 12); dir.writeUInt16LE(DOS_DATE, 14); dir.writeUInt32LE(crc, 16); dir.writeUInt32LE(size, 20); dir.writeUInt32LE(size, 24);
    dir.writeUInt16LE(name.length, 28); dir.writeUInt32LE((0o100644 << 16) >>> 0, 38); dir.writeUInt32LE(offset, 42);
    parts.push(local, name, e.data);
    central.push(dir, name);
    offset += 30 + name.length + size;
  }
  const cd = Buffer.concat(central), end = Buffer.alloc(22);
  end.writeUInt32LE(0x06054b50, 0); end.writeUInt16LE(entries.length, 8); end.writeUInt16LE(entries.length, 10);
  end.writeUInt32LE(cd.length, 12); end.writeUInt32LE(offset, 16);
  return Buffer.concat([...parts, cd, end]);
}

export function readZip(buf: Buffer): { name: string; data: Buffer }[] {
  const eocd = buf.length - 22;
  if (eocd < 0 || buf.readUInt32LE(eocd) !== 0x06054b50) throw new Error('not a package zip: no end record');
  const count = buf.readUInt16LE(eocd + 10), out: { name: string; data: Buffer }[] = [];
  let p = buf.readUInt32LE(eocd + 16);
  for (let i = 0; i < count; i++) {
    if (buf.readUInt32LE(p) !== 0x02014b50) throw new Error('not a package zip: broken central directory');
    const method = buf.readUInt16LE(p + 10), crc = buf.readUInt32LE(p + 16), size = buf.readUInt32LE(p + 20);
    const nameLength = buf.readUInt16LE(p + 28), extra = buf.readUInt16LE(p + 30), comment = buf.readUInt16LE(p + 32), local = buf.readUInt32LE(p + 42);
    const name = buf.toString('utf8', p + 46, p + 46 + nameLength);
    if (method !== 0) throw new Error(`${name}: compressed entry (a package stores its files)`);
    const start = local + 30 + buf.readUInt16LE(local + 26) + buf.readUInt16LE(local + 28), data = buf.subarray(start, start + size);
    if ((crc32(data) >>> 0) !== crc) throw new Error(`${name}: CRC mismatch`);
    out.push({ name, data });
    p += 46 + nameLength + extra + comment;
  }
  return out;
}

/** The package's entries for a release: frozen files, the record, and the bank WAVs, in path order. */
export function packageEntries(release: Release = loadRelease(), bank: BankFile = loadBank(join(INSTRUMENT_DIR, 'bank'))) {
  const problems = checkRelease(release);
  if (problems.length) throw new Error(`checkout does not match release ${release.version}:\n  ${problems.join('\n  ')}`);
  const wavs = verifyBankFiles(join(INSTRUMENT_DIR, 'bank'), bank);
  if (wavs.missing.length || wavs.mismatched.length) throw new Error(`bank WAVs not ready (${wavs.missing.length} missing, ${wavs.mismatched.length} differ): cut them with build-bank.ts or import a package`);
  const names = [...Object.keys(release.files), PREFIX + 'release.json', ...bank.samples.map(s => PREFIX + 'bank/' + s.file)].sort();
  return names.map(name => ({ name, data: readFileSync(join(ROOT, name)) }));
}

/** Problems with a package zip (empty: complete and intact): every frozen file and every WAV, nothing else. */
export function verifyPackage(zip: Buffer): { problems: string[]; release: Release | null; entries: number } {
  const entries = readZip(zip), byName = new Map(entries.map(e => [e.name, e.data])), problems: string[] = [];
  const record = byName.get(PREFIX + 'release.json'), bankJson = byName.get(PREFIX + 'bank/bank.json');
  if (!record || !bankJson) return { problems: ['release.json or bank/bank.json missing'], release: null, entries: entries.length };
  const release: Release = JSON.parse(record.toString('utf8')), bank: BankFile = JSON.parse(bankJson.toString('utf8'));
  const expected = new Map<string, string>(Object.entries(release.files));
  for (const s of bank.samples) expected.set(PREFIX + 'bank/' + s.file, s.sha256);
  for (const [name, hash] of expected) {
    const data = byName.get(name);
    if (!data) problems.push(`${name}: missing`);
    else if (sha256(data) !== hash) problems.push(`${name}: hash differs`);
  }
  for (const name of byName.keys()) if (!expected.has(name) && name !== PREFIX + 'release.json') problems.push(`${name}: not part of the release`);
  if (bank.fingerprint !== release.bank.fingerprint) problems.push('bank fingerprint differs from the release');
  return { problems, release, entries: entries.length };
}

function cutRelease(version: string, date: string): Release {
  const bank = loadBank(join(INSTRUMENT_DIR, 'bank'));
  const previous: Partial<Release> = existsSync(RELEASE_PATH) ? loadRelease() : {};
  const files: Record<string, string> = {};
  for (const f of instrumentFiles()) files[f] = sha256(readFileSync(join(ROOT, f)));
  return {
    schema: 'daemonv12.human-percussion-lab.release/1', instrument: 'meinl-hand-drum-001', title: bank.title, version, status: 'frozen',
    frozenOn: date, approvedBy: previous.approvedBy ?? 'the owner', requires: { daemonv12: '>=0.7.0', node: '>=22.18.0' },
    formats: { score: 'daemonv12.meinl-hand-drum-001.score/1', ensemble: 'daemonv12.meinl-hand-drum-001.ensemble/1', bank: bank.schema },
    bank: {
      fingerprint: bank.fingerprint, samples: bank.samples.length, articulations: bank.articulations.length,
      seconds: Math.round((10 * bank.samples.reduce((t, s) => t + s.frames, 0)) / bank.sampleRate) / 10, sampleRate: bank.sampleRate,
    },
    package: packageName({ instrument: 'meinl-hand-drum-001', version }),
    files,
  };
}

if (import.meta.main) {
  const [command, a, b] = process.argv.slice(2);
  if (command === 'check') {
    const release = loadRelease(), problems = checkRelease(release), wavs = verifyBankFiles(join(INSTRUMENT_DIR, 'bank'));
    for (const p of problems) console.error(p);
    console.log(`release ${release.version}: ${Object.keys(release.files).length} files ${problems.length ? `- ${problems.length} problem(s)` : 'intact'}`);
    console.log(`bank: ${wavs.present} of ${release.bank.samples} WAVs match bank.json${wavs.missing.length ? ` (${wavs.missing.length} missing: cut them with build-bank.ts or import the package)` : ''}${wavs.mismatched.length ? ` (${wavs.mismatched.length} differ)` : ''}`);
    process.exit(problems.length || wavs.mismatched.length ? 1 : 0);
  } else if (command === 'verify' && a) {
    const zip = readFileSync(a), { problems, release, entries } = verifyPackage(zip);
    for (const p of problems) console.error(p);
    console.log(`${a}: ${entries} entries, sha256 ${sha256(zip)}; ${release ? `release ${release.version}` : 'no release record'}: ${problems.length ? `${problems.length} problem(s)` : 'complete and intact'}`);
    process.exit(problems.length ? 1 : 0);
  } else if (command === 'zip' && a) {
    const release = loadRelease(), zip = storeZip(packageEntries(release)), out = join(a, packageName(release));
    mkdirSync(a, { recursive: true });
    writeFileSync(out, zip);
    console.log(`${out}: ${zip.length} bytes, sha256 ${sha256(zip)}`);
  } else if (command === 'release' && a && b) {
    writeFileSync(RELEASE_PATH, JSON.stringify(cutRelease(a, b), null, 1) + '\n');
    console.log(`release ${a} (${b}) -> ${RELEASE_PATH}`);
  } else {
    console.error('usage: node package.ts check | verify PACKAGE.zip | zip OUT_DIR | release VERSION DATE');
    process.exit(2);
  }
}
