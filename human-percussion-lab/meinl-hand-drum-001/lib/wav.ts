/**
 * Minimal RIFF/WAVE PCM16 reader and canonical writer for the MEINL HAND DRUM 001 pipeline.
 * Reads only signed 16-bit PCM (format tag 1), the only format the source recordings and the DaemonV12 sampler use.
 * Writes the same canonical 44-byte header the engine writes, so bank files carry no metadata or timestamps.
 */
import { readFileSync } from 'node:fs';

export interface Pcm16 {
  sampleRate: number;
  channels: number;
  frames: number;
  /** interleaved samples */
  samples: Int16Array;
}

export function parseWav(bytes: Uint8Array): Pcm16 {
  const b = Buffer.from(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  if (b.length < 12 || b.toString('ascii', 0, 4) !== 'RIFF' || b.toString('ascii', 8, 12) !== 'WAVE') throw new Error('not a RIFF/WAVE file');
  const end = Math.min(b.length, b.readUInt32LE(4) + 8);
  let offset = 12;
  let fmt: { tag: number; channels: number; rate: number; bits: number; align: number } | undefined;
  let data: { start: number; size: number } | undefined;
  while (offset + 8 <= end) {
    const id = b.toString('ascii', offset, offset + 4), size = b.readUInt32LE(offset + 4), start = offset + 8;
    if (start + size > end) throw new Error(`truncated ${id} chunk`);
    if (id === 'fmt ') fmt = { tag: b.readUInt16LE(start), channels: b.readUInt16LE(start + 2), rate: b.readUInt32LE(start + 4), align: b.readUInt16LE(start + 12), bits: b.readUInt16LE(start + 14) };
    else if (id === 'data') data = { start, size };
    offset = start + size + (size % 2);
  }
  if (!fmt || !data) throw new Error('missing fmt or data chunk');
  if (fmt.tag !== 1 || fmt.bits !== 16) throw new Error(`unsupported WAV format: tag ${fmt.tag}, ${fmt.bits}-bit (PCM16 required)`);
  if (fmt.align !== fmt.channels * 2 || data.size % fmt.align !== 0) throw new Error('inconsistent PCM frame layout');
  const count = data.size / 2;
  const samples = new Int16Array(count);
  for (let i = 0; i < count; i++) samples[i] = b.readInt16LE(data.start + 2 * i);
  return { sampleRate: fmt.rate, channels: fmt.channels, frames: count / fmt.channels, samples };
}

export const readWav = (path: string): Pcm16 => parseWav(readFileSync(path));

/** Canonical PCM16 WAV bytes (44-byte header, no extra chunks). */
export function encodeWav(pcm: Pcm16): Buffer {
  const dataBytes = pcm.samples.length * 2;
  const out = Buffer.alloc(44 + dataBytes);
  out.write('RIFF', 0, 'ascii'); out.writeUInt32LE(36 + dataBytes, 4); out.write('WAVE', 8, 'ascii');
  out.write('fmt ', 12, 'ascii'); out.writeUInt32LE(16, 16); out.writeUInt16LE(1, 20); out.writeUInt16LE(pcm.channels, 22);
  out.writeUInt32LE(pcm.sampleRate, 24); out.writeUInt32LE(pcm.sampleRate * pcm.channels * 2, 28); out.writeUInt16LE(pcm.channels * 2, 32); out.writeUInt16LE(16, 34);
  out.write('data', 36, 'ascii'); out.writeUInt32LE(dataBytes, 40);
  for (let i = 0; i < pcm.samples.length; i++) out.writeInt16LE(pcm.samples[i]!, 44 + 2 * i);
  return out;
}

/** Mono float view in [-1, 1) (channel average for multichannel input). */
export function toMonoFloat(pcm: Pcm16): Float64Array {
  const out = new Float64Array(pcm.frames);
  for (let f = 0; f < pcm.frames; f++) {
    let s = 0;
    for (let c = 0; c < pcm.channels; c++) s += pcm.samples[f * pcm.channels + c]!;
    out[f] = s / pcm.channels / 32768;
  }
  return out;
}
