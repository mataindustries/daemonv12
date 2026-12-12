/**
 * Source custody for MEINL HAND DRUM 001. The owner's original recordings live in the owner's private Google Drive and
 * are never modified, committed or uploaded. Every tool reads a local copy and refuses to run unless its size and
 * SHA-256 match this manifest.
 */
import { createHash } from 'node:crypto';
import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

export const INSTRUMENT_DIR = fileURLToPath(new URL('..', import.meta.url));
export const SOURCE_MANIFEST_PATH = join(INSTRUMENT_DIR, 'source-manifest.json');

export type SourceRole = 'articulation' | 'phrase' | 'performance';
export interface SourceEntry {
  id: string;
  /** path inside the owner's Drive (folder/file titles) */
  drivePath: string;
  file: string;
  role: SourceRole;
  /** what the owner says the file contains */
  ownerLabel: string;
  bytes: number;
  sha256: string;
  format: { sampleRate: number; channels: number; bitsPerSample: number; frames: number; seconds: number };
}
export interface SourceManifest {
  schema: 'daemonv12.human-percussion-lab.source-manifest/1';
  instrument: string;
  custody: string;
  sources: SourceEntry[];
}

export const loadSourceManifest = (): SourceManifest => JSON.parse(readFileSync(SOURCE_MANIFEST_PATH, 'utf8'));
export const sha256 = (bytes: Uint8Array) => createHash('sha256').update(bytes).digest('hex');

/** Reads every source from `dir` (by file name) and verifies size and hash. Throws with every mismatch listed. */
export function readVerifiedSources(dir: string, manifest = loadSourceManifest()): Map<string, Buffer> {
  const out = new Map<string, Buffer>(), problems: string[] = [];
  for (const s of manifest.sources) {
    const path = join(dir, s.file);
    if (!existsSync(path)) { problems.push(`${s.file}: missing in ${dir}`); continue; }
    const bytes = readFileSync(path);
    if (bytes.length !== s.bytes) problems.push(`${s.file}: ${bytes.length} bytes, manifest says ${s.bytes}`);
    else if (sha256(bytes) !== s.sha256) problems.push(`${s.file}: SHA-256 differs from the manifest`);
    else out.set(s.id, bytes);
  }
  if (problems.length) throw new Error(`source verification failed:\n  ${problems.join('\n  ')}`);
  return out;
}
