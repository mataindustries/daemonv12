/**
 * Compare MEINL HAND DRUM 001 with the owner's original freestyle performance.
 *
 *   node human-percussion-lab/meinl-hand-drum-001/compare.ts SOURCES_DIR OUT_DIR
 *
 * 1. Transcribes the freestyle recording (every analysed onset, see lib/transcribe.ts) into an instrument score:
 *    comparison/freestyle-score.json, with the decision for every event in comparison/freestyle-transcription.json.
 * 2. Plays the score on the instrument through the DaemonV12 renderer (OUT_DIR/instrument/).
 * 3. Measures both the same way: attack time, loudness and attack spectrum at every transcribed stroke, the 10 ms
 *    loudness envelope, the octave-band spectrum, programme loudness. It also searches DaemonV12's highpass/lowpass
 *    pairs for the one whose response would bring the instrument's spectrum closest to the freestyle recording's, to
 *    show how much of the remaining difference a filter could take out. Numbers go to comparison/freestyle-metrics.json.
 * 4. Writes a private A/B audition: the original, 1.5 s of silence, the instrument (OUT_DIR/freestyle-ab.wav, .mp3).
 *
 * The audio never leaves OUT_DIR; the committed files hold measurements and decisions only.
 */
import { spawnSync } from 'node:child_process';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { dcFreeMono, type SourceAnalysis, type Stroke } from './lib/analysis.ts';
import { loadBank } from './lib/bank.ts';
import { bandPower, db, filter, median, percentile, powerSpectrum, rmsEnvelopeDb, type Biquad } from './lib/dsp.ts';
import { measureStroke, strokeContext, type StrokeContext } from './lib/features.ts';
import { detectOnsets } from './lib/onsets.ts';
import { INSTRUMENT_DIR, readVerifiedSources } from './lib/sources.ts';
import { decideAll, sounds, trainCentroids, transcribe, TRANSCRIBE, type PerformanceEvent, type TranscribedEvent } from './lib/transcribe.ts';
import { encodeWav, parseWav, readWav, toMonoFloat, type Pcm16 } from './lib/wav.ts';
import type { Score } from './lib/instrument.ts';
import { ANALYSIS_PATH, fixed } from './analyze.ts';
import { BANK_DIR } from './build-bank.ts';
import { prepare, render, REPO_ROOT } from './perform.ts';

export const COMPARISON_DIR = join(INSTRUMENT_DIR, 'comparison');
const SOURCE = 'freestyle';
const ms = (v: number, sr: number) => Math.round((v * sr) / 1000);

/** Filter grid searched for a recording-chain match (Hz; 0 = no filter). */
export const CHAIN_MATCH = { highpassHz: [0, 40, 50, 63, 80, 100, 125], lowpassHz: [1000, 1250, 1600, 2000, 2500, 3150, 4000, 5000, 6300, 8000, 0] } as const;
const OCTAVES = [63, 125, 250, 500, 1000, 2000, 4000, 8000, 16000];
const N_FFT = 4096;

/** 80-1000 Hz band power of the 23 ms window starting at `start`. */
const lowBand = (x: Float64Array, start: number, sr: number) => bandPower(powerSpectrum(x, start, 1024, 4096), sr, 4096, 80, 1000);

/**
 * Every analysed onset of the performance with what the transcription needs to decide and to set velocity.
 * Onsets inside a ring are re-located: the detector's refinement stops at the start of its 11.6 ms window when the
 * head is already ringing, about 10 ms before the click. Their onset becomes the click's half-maximum time (see
 * attackTimes) minus the lead the recording's clean strokes have between onset and half-maximum.
 */
export function performanceEvents(a: SourceAnalysis, ctx: StrokeContext): PerformanceEvent[] {
  const sr = a.sampleRate;
  const lead = median(attackTimes(ctx.x, a.strokes.map(s => s.onset), sr).map((t, i) => t - a.strokes[i]!.onset));
  const onsets = [...a.strokes.map(s => ({ sample: s.onset, stroke: s as Stroke | null, clickDb: s.strengthDb })),
    ...a.secondary.map(s => ({ sample: attackTimes(ctx.x, [s.sample], sr, 5)[0]! - Math.round(lead), stroke: null, clickDb: s.strengthDb }))].sort((p, q) => p.sample - q.sample);
  return onsets.map((o, i) => {
    const next = onsets[i + 1]?.sample ?? null;
    // clean strokes keep the features the bank was classified with; an onset inside a ring is measured up to the next onset
    const f = o.stroke ?? measureStroke(ctx, o.sample, next);
    const after = o.sample + ms(40, sr);
    const lowDropDb = next !== null && next < after + 1024 ? null : db(lowBand(ctx.x, after, sr)) - db(lowBand(ctx.x, o.sample - ms(25, sr), sr));
    return { sample: o.sample, kind: o.stroke ? 'stroke' as const : 'secondary' as const, clickDb: o.clickDb, lowDropDb, loudnessDb: NaN, features: f };
  });
}

/** Measurements of each event from its onset to 150 ms or the next transcribed onset. */
const eventMeasures = (ctx: StrokeContext, samples: number[], bounds: number[]) => samples.map(s => measureStroke(ctx, s, bounds.find(b => b > s) ?? null));

const stats = (v: number[]) => {
  const abs = v.map(Math.abs);
  return { n: v.length, mean: v.reduce((t, x) => t + x, 0) / (v.length || 1), median: median(v), medianAbs: median(abs), p90Abs: percentile(abs, 0.9), maxAbs: Math.max(0, ...abs) };
};
function pearson(a: number[], b: number[]): number {
  const n = a.length, ma = a.reduce((t, x) => t + x, 0) / n, mb = b.reduce((t, x) => t + x, 0) / n;
  let sab = 0, saa = 0, sbb = 0;
  for (let i = 0; i < n; i++) { sab += (a[i]! - ma) * (b[i]! - mb); saa += (a[i]! - ma) ** 2; sbb += (b[i]! - mb) ** 2; }
  return sab / Math.sqrt(saa * sbb);
}

/** Welch average power spectrum (Hann, N_FFT, half overlap). */
function averageSpectrum(x: Float64Array): Float64Array {
  const acc = new Float64Array(N_FFT / 2 + 1);
  for (let s = 0; s + N_FFT <= x.length; s += N_FFT / 2) { const p = powerSpectrum(x, s, N_FFT); for (let k = 0; k < acc.length; k++) acc[k] = acc[k]! + p[k]!; }
  return acc;
}
/** Octave bands (63 Hz - 16 kHz) of an average spectrum, each relative to the whole spectrum above 44 Hz (dB). */
function octaves(spec: Float64Array, sr: number): number[] {
  const total = bandPower(spec, sr, N_FFT, 44, sr / 2);
  return OCTAVES.map(fc => db(bandPower(spec, sr, N_FFT, fc / Math.SQRT2, Math.min(sr / 2, fc * Math.SQRT2))) - db(total));
}

/** RBJ biquads as FFmpeg's `highpass`/`lowpass` with p=2 (Q 0.707), which DaemonV12's filter effects use. */
function biquad(type: 'highpass' | 'lowpass', hz: number, sr: number): Biquad {
  const w = (2 * Math.PI * hz) / sr, alpha = Math.sin(w) / (2 * Math.SQRT1_2), c = Math.cos(w), a0 = 1 + alpha;
  const b = type === 'lowpass' ? [(1 - c) / 2, 1 - c, (1 - c) / 2] : [(1 + c) / 2, -(1 + c), (1 + c) / 2];
  return { b0: b[0]! / a0, b1: b[1]! / a0, b2: b[2]! / a0, a1: (-2 * c) / a0, a2: (1 - alpha) / a0 };
}
function power(q: Biquad, f: number, sr: number): number {
  const w = (2 * Math.PI * f) / sr, cr = (k: number) => Math.cos(k * w), ci = (k: number) => -Math.sin(k * w);
  const nr = q.b0 + q.b1 * cr(1) + q.b2 * cr(2), ni = q.b1 * ci(1) + q.b2 * ci(2);
  const dr = 1 + q.a1 * cr(1) + q.a2 * cr(2), di = q.a1 * ci(1) + q.a2 * ci(2);
  return (nr * nr + ni * ni) / (dr * dr + di * di);
}
/** The filter pair whose response brings the instrument's octave spectrum closest (RMS dB) to the original's. */
export function chainMatch(instrument: Float64Array, original: Float64Array, sr: number) {
  const target = octaves(original, sr), unfiltered = octaves(instrument, sr);
  const before = Math.sqrt(unfiltered.reduce((t, b, i) => t + (b - target[i]!) ** 2, 0) / unfiltered.length);
  let best = { highpassHz: 0, lowpassHz: 0, rmsDb: Infinity, unfilteredRmsDb: before };
  for (const hp of CHAIN_MATCH.highpassHz) for (const lp of CHAIN_MATCH.lowpassHz) {
    const qs = [...(hp ? [biquad('highpass', hp, sr)] : []), ...(lp ? [biquad('lowpass', lp, sr)] : [])];
    const shaped = instrument.map((p, k) => qs.reduce((t, q) => t * power(q, (k * sr) / N_FFT, sr), p));
    const bands = octaves(shaped, sr);
    const rmsDb = Math.sqrt(bands.reduce((t, b, i) => t + (b - target[i]!) ** 2, 0) / bands.length);
    if (rmsDb < best.rmsDb - 1e-9) best = { highpassHz: hp, lowpassHz: lp, rmsDb, unfilteredRmsDb: before };
  }
  return best;
}

/**
 * Attack time of each event in a signal: the first sample where the >2 kHz energy (1 ms window) reaches half of its
 * maximum within -`beforeMs`..+25 ms of the event. The contact click dominates that band, the ring of earlier strokes
 * does not. Onsets are at least 30 ms apart, so the window holds one click.
 */
function attackTimes(x: Float64Array, at: number[], sr: number, beforeMs = 5): number[] {
  const out: number[] = [];
  for (const t of at) {
    const lo = Math.max(0, t - ms(beforeMs, sr)), hi = Math.min(x.length, t + ms(25, sr)), w = ms(1, sr);
    const seg = filter(x.subarray(Math.max(0, lo - 2048), hi), [biquad('highpass', 2000, sr)]), off = lo - Math.max(0, lo - 2048);
    const e = new Float64Array(hi - lo);
    let acc = 0;
    for (let i = 0; i < seg.length; i++) { acc += seg[i]! * seg[i]!; if (i >= w) acc -= seg[i - w]! * seg[i - w]!; if (i >= off) e[i - off] = acc; }
    let peak = 0;
    for (const v of e) peak = Math.max(peak, v);
    let i = 0;
    while (i < e.length && e[i]! < peak / 2) i++;
    out.push(lo + i);
  }
  return out;
}

function analyzeCli(wav: string) {
  const r = spawnSync(process.execPath, [join(REPO_ROOT, 'bin/daemonv12.js'), 'analyze', wav, '--json'], { encoding: 'utf8' });
  if (r.status !== 0) throw new Error(`analyze failed: ${r.stdout}${r.stderr}`);
  const a = JSON.parse(r.stdout).analysis;
  return { seconds: a.durationSeconds, integratedLufs: a.integratedLufs, loudnessRangeLu: a.loudnessRangeLu, peakDbfs: a.peakDbfs, truePeakDbfs: a.truePeakDbfs };
}

/** Render a score (with optional master section) into `dir`; returns the stereo render and its mono mix. */
function play(score: Score, dir: string, master?: Record<string, unknown>) {
  const { project, report } = prepare(score, dir);
  const p = master ? { ...project, master } : project;
  writeFileSync(join(dir, 'project.json'), JSON.stringify(p, null, 1) + '\n');
  writeFileSync(join(dir, 'report.json'), JSON.stringify(report, null, 1) + '\n');
  render(join(dir, 'project.json'), join(dir, 'render'), 'wav');
  const pcm = readWav(join(dir, 'render', 'project.wav'));
  return { pcm, mono: toMonoFloat(pcm), report: report.parts[0]!, programme: analyzeCli(join(dir, 'render', 'project.wav')) };
}

/** Everything measured on one version against the original. */
function measure(version: Float64Array, original: StrokeContext, sounding: { e: TranscribedEvent; sample: number }[], bounds: number[], floorDb: number, sr: number) {
  const raw = Int16Array.from(version, v => Math.max(-32768, Math.min(32767, Math.round(v * 32768))));
  const ctx = strokeContext(version, raw, sr, floorDb);
  const at = sounding.map(s => s.sample);
  const mo = eventMeasures(original, at, bounds), mv = eventMeasures(ctx, at, bounds);
  const loud = (keep: (d: string) => boolean) => stats(sounding.flatMap(({ e }, i) => keep(e.decision) ? [mv[i]!.loudnessDb - mo[i]!.loudnessDb] : []));
  const n = original.x.length;
  const floor = (e: Float64Array) => e.map(v => Math.max(v, floorDb));
  const eo = floor(rmsEnvelopeDb(original.x, 441, 441, 0, n)), ev = floor(rmsEnvelopeDb(version, 441, 441, 0, Math.min(n, version.length)));
  const active: number[] = [];
  for (let k = 0; k < Math.min(eo.length, ev.length); k++) if (Math.max(eo[k]!, ev[k]!) > floorDb + 10) active.push(k);
  const envDiff = active.map(k => ev[k]! - eo[k]!);
  const so = octaves(averageSpectrum(original.x), sr), sv = octaves(averageSpectrum(version.subarray(0, n)), sr);
  const detected = detectOnsets(version, sr).onsets.map(o => o.sample);
  const to = attackTimes(original.x, at, sr), tv = attackTimes(version, at, sr);
  return {
    attackTimingMs: stats(at.map((_, i) => (1000 * (tv[i]! - to[i]!)) / sr)),
    onsetDetector: { detected: detected.length, extra: detected.filter(d => !at.some(s => Math.abs(d - s) <= ms(15, sr))).length },
    loudnessErrorDb: { all: loud(() => true), cleanStrokes: loud(d => d === 'stroke'), strokesInsideRing: loud(d => d === 'ghost'), mutedStrokes: loud(d => d === 'muted'),
      correlation: pearson(mo.map(m => m.loudnessDb), mv.map(m => m.loudnessDb)) },
    attackSpectrum: {
      transientCentroidOctaves: stats(at.map((_, i) => Math.log2(mv[i]!.transientCentroidHz / mo[i]!.transientCentroidHz))),
      highRatioDb: stats(at.map((_, i) => mv[i]!.highRatioDb - mo[i]!.highRatioDb)),
      fundamentalHz: stats(sounding.flatMap(({ e }, i) => e.decision === 'stroke' ? [mv[i]!.fundamentalHz - mo[i]!.fundamentalHz] : [])),
    },
    envelope: { frames: active.length, differenceDb: stats(envDiff), within3dB: envDiff.filter(d => Math.abs(d) <= 3).length / (envDiff.length || 1),
      correlation: pearson(active.map(k => eo[k]!), active.map(k => ev[k]!)) },
    octaveSpectrumDb: OCTAVES.map((hz, i) => ({ hz, original: so[i]!, version: sv[i]!, difference: sv[i]! - so[i]! })),
    events: sounding.map(({ e }, i) => ({ seconds: e.seconds, decision: e.decision, articulation: e.articulation, velocity: e.velocity,
      originalDb: mo[i]!.loudnessDb, versionDb: mv[i]!.loudnessDb, originalCentroidHz: mo[i]!.transientCentroidHz, versionCentroidHz: mv[i]!.transientCentroidHz })),
  };
}

export function compareFreestyle(sourcesDir: string, outDir: string) {
  const out = resolve(outDir);
  mkdirSync(COMPARISON_DIR, { recursive: true });
  const sources = readVerifiedSources(sourcesDir), bytes = sources.get(SOURCE)!;
  const analysis = JSON.parse(readFileSync(ANALYSIS_PATH, 'utf8'));
  const a: SourceAnalysis = analysis.sources.find((s: SourceAnalysis) => s.id === SOURCE);
  const bank = loadBank(BANK_DIR);
  const centroids = trainCentroids(bank, analysis);

  // 1. transcription
  const wav = parseWav(bytes), sr = wav.sampleRate, floorDb = a.measuredAgainstFloorDb;
  const original = strokeContext(dcFreeMono(wav.samples, a.dc.pcm), wav.samples, sr, floorDb);
  const events = performanceEvents(a, original);
  const decisions = decideAll(events, centroids, sr);
  const bounds = events.filter((_, i) => decisions[i]!.decision !== 'omitted').map(e => e.sample);
  eventMeasures(original, events.map(e => e.sample), bounds).forEach((m, i) => { events[i]!.loudnessDb = m.loudnessDb; });
  const { score, account } = transcribe(events, decisions, bank, {
    sampleRate: sr, title: 'MEINL HAND DRUM 001 - freestyle, transcribed',
    description: 'The owner\'s freestyle performance (Small-handdrum.wav), transcribed by compare.ts: one note per stroke the analysis found, at the recorded time (120 BPM, so beat = 2 x seconds), the nearest recorded articulation and the measured loudness as velocity.',
  });
  writeFileSync(join(COMPARISON_DIR, 'freestyle-score.json'), JSON.stringify(score, null, 1) + '\n');
  const tally: Record<string, number> = {}, articulations: Record<string, number> = {};
  for (const e of account) {
    tally[e.decision] = (tally[e.decision] ?? 0) + 1;
    if (e.articulation) articulations[e.articulation] = (articulations[e.articulation] ?? 0) + 1;
  }
  writeFileSync(join(COMPARISON_DIR, 'freestyle-transcription.json'), JSON.stringify(fixed({
    schema: 'daemonv12.meinl-hand-drum-001.transcription/1', source: SOURCE, rules: TRANSCRIBE,
    classifier: { features: ['log2 transient centroid', 'high-band ratio dB', 'log2 body centroid', 'tone - fundamental dB', 'third - fundamental dB', 'fundamental Hz'], ...centroids },
    decisions: tally, articulations, events: account,
  }), null, 1) + '\n');

  // 2. the score on the instrument (played TRANSCRIBE.levelDb under the recorded level; measured with it added back)
  const inst = play(score, join(out, 'instrument'));
  const back = 10 ** (-TRANSCRIBE.levelDb / 20);
  const asRecorded = inst.mono.map(v => v * back);
  const match = chainMatch(averageSpectrum(asRecorded.subarray(0, original.x.length)), averageSpectrum(original.x), sr);

  // 3. measurements
  const sounding = account.map((e, i) => ({ e, sample: events[i]!.sample })).filter(({ e }) => sounds(e));
  const leadIn = (x: Float64Array) => db(x.subarray(0, Math.max(1, sounding[0]!.sample - ms(20, sr))).reduce((t, v) => t + v * v, 0) / Math.max(1, sounding[0]!.sample - ms(20, sr)));
  const metrics = {
    schema: 'daemonv12.meinl-hand-drum-001.comparison/1', source: SOURCE,
    method: `Both signals mono (the render is centre-panned at unity, so its channel average is the instrument), the instrument with the ${-TRANSCRIBE.levelDb} dB it was played under the recorded level added back. Event measurements start at the transcribed onset and end at 150 ms or the next transcribed onset, as in the analysis. Attack time: first sample where the >2 kHz energy (1 ms) reaches half its maximum within -5..+25 ms of the onset. Envelopes are 10 ms RMS, floored at the chain noise floor.`,
    transcription: { events: account.length, decisions: tally, articulations, strokesPlayed: inst.report.stats.strokes, samplesUsed: inst.report.stats.samplesUsed,
      clampedLouder: account.filter(e => (e.clampedDb ?? 0) > 0.5).length, clampedSofter: account.filter(e => (e.clampedDb ?? 0) < -0.5).length, warnings: inst.report.warnings,
      originalOnsets: a.strokes.length + a.secondary.length },
    leadInDb: { original: leadIn(original.x), instrument: leadIn(asRecorded) },
    programme: { original: analyzeCli(join(sourcesDir, 'Small-handdrum.wav')), instrument: { ...inst.programme, asPlayedLevelDb: TRANSCRIBE.levelDb,
      integratedLufsAsRecorded: inst.programme.integratedLufs - TRANSCRIBE.levelDb, peakDbfsAsRecorded: inst.programme.peakDbfs - TRANSCRIBE.levelDb },
      unweightedRmsDbfs: { original: db(original.x.reduce((t, v) => t + v * v, 0) / original.x.length), instrument: db(asRecorded.reduce((t, v, i) => i < original.x.length ? t + v * v : t, 0) / original.x.length) } },
    filterSearch: { ...match, searched: CHAIN_MATCH },
    sourceOctaveSpectraDb: { bandsHz: OCTAVES, ...Object.fromEntries(analysis.sources.map((src: SourceAnalysis) => {
      const w = parseWav(sources.get(src.id)!);
      return [src.id, octaves(averageSpectrum(dcFreeMono(w.samples, src.dc.pcm)), sr)];
    })) },
    instrument: measure(asRecorded, original, sounding, bounds, floorDb, sr),
  };
  writeFileSync(join(COMPARISON_DIR, 'freestyle-metrics.json'), JSON.stringify(fixed(metrics), null, 1) + '\n');

  // 4. private audition: the original at the instrument's playing level (mono on both channels), 1.5 s of silence, the instrument
  const down = 10 ** (TRANSCRIBE.levelDb / 20);
  const parts: Pcm16[] = [{ sampleRate: sr, channels: 2, frames: wav.frames, samples: Int16Array.from({ length: wav.frames * 2 }, (_, j) => Math.round((wav.samples[j >> 1]! - a.dc.pcm) * down)) }, inst.pcm];
  const gap = Math.round(1.5 * sr), frames = parts.reduce((t, p) => t + p.frames, 0) + gap * (parts.length - 1);
  const all = new Int16Array(frames * 2);
  let at = 0;
  for (const p of parts) { all.set(p.samples, 2 * at); at += p.frames + gap; }
  const abWav = join(out, 'freestyle-ab.wav');
  writeFileSync(abWav, encodeWav({ sampleRate: sr, channels: 2, frames, samples: all }));
  const mp3 = spawnSync(process.env.DAEMONV12_FFMPEG || 'ffmpeg', ['-hide_banner', '-loglevel', 'error', '-y', '-i', abWav, '-map_metadata', '-1', '-c:a', 'libmp3lame', '-b:a', '192k', '-ar', '44100', '-ac', '2', join(out, 'freestyle-ab.mp3')], { encoding: 'utf8' });
  if (mp3.status !== 0) throw new Error(`ffmpeg failed: ${mp3.stderr}`);
  return { metrics, audition: { file: join(out, 'freestyle-ab.mp3'), sections: parts.map((p, i) => ({ part: ['original', 'instrument'][i], seconds: p.frames / sr })) } };
}

if (import.meta.main) {
  const [dir, outDir] = process.argv.slice(2);
  if (!dir || !outDir) { console.error('usage: node compare.ts SOURCES_DIR OUT_DIR'); process.exit(2); }
  const { metrics: m, audition } = compareFreestyle(dir, outDir);
  const f = (v: number) => v.toFixed(2);
  console.log(`transcribed ${m.transcription.events} events: ${JSON.stringify(m.transcription.decisions)}; articulations ${JSON.stringify(m.transcription.articulations)}`);
  const fs = m.filterSearch;
  console.log(`filter search: best highpass ${fs.highpassHz || 'none'} / lowpass ${fs.lowpassHz || 'none'}: octave RMS ${f(fs.unfilteredRmsDb)} -> ${f(fs.rmsDb)} dB`);
  const v = m.instrument, p = m.programme.instrument;
  console.log(`instrument at the recorded level: ${p.integratedLufsAsRecorded} LUFS / LRA ${p.loudnessRangeLu}, peak ${f(p.peakDbfsAsRecorded)} dBFS (original ${m.programme.original.integratedLufs} / ${m.programme.original.loudnessRangeLu}, ${f(m.programme.original.peakDbfs)}); unweighted RMS ${f(m.programme.unweightedRmsDbfs.instrument)} vs ${f(m.programme.unweightedRmsDbfs.original)} dBFS`);
  console.log(`  attack time median |dt| ${f(v.attackTimingMs.medianAbs)} ms, p90 ${f(v.attackTimingMs.p90Abs)} ms, max ${f(v.attackTimingMs.maxAbs)} ms`);
  console.log(`  stroke loudness median |e| ${f(v.loudnessErrorDb.all.medianAbs)} dB (clean ${f(v.loudnessErrorDb.cleanStrokes.medianAbs)}, in ring ${f(v.loudnessErrorDb.strokesInsideRing.medianAbs)}), p90 ${f(v.loudnessErrorDb.all.p90Abs)}, r ${f(v.loudnessErrorDb.correlation)}`);
  console.log(`  envelope r ${f(v.envelope.correlation)}, median |d| ${f(v.envelope.differenceDb.medianAbs)} dB, ${(100 * v.envelope.within3dB).toFixed(0)}% within 3 dB; attack centroid ${f(v.attackSpectrum.transientCentroidOctaves.median)} oct, high ratio ${f(v.attackSpectrum.highRatioDb.median)} dB`);
  console.log(`  octaves ${v.octaveSpectrumDb.map(b => `${b.hz}:${b.difference >= 0 ? '+' : ''}${b.difference.toFixed(1)}`).join(' ')}`);
  console.log(`  onset detector: ${v.onsetDetector.detected} onsets (original ${m.transcription.originalOnsets}), ${v.onsetDetector.extra} not at a transcribed stroke`);
  console.log(`lead-in: original ${f(m.leadInDb.original)} dBFS, instrument ${f(m.leadInDb.instrument)} dBFS`);
  console.log(`audition -> ${audition.file} (${audition.sections.map(s => `${s.part} ${s.seconds.toFixed(1)} s`).join(', ')})`);
}
