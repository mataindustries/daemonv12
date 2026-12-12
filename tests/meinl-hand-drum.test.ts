/**
 * MEINL HAND DRUM 001 (human-percussion-lab/meinl-hand-drum-001): stroke detection and measurement, extraction,
 * velocity layers, the playable instrument (velocity law, round robin, damping, rolls, tuning), the transcription used
 * for the freestyle comparison, and the committed analysis/plan/bank/demo files. Everything is deterministic.
 *
 * The owner's recordings and the bank WAVs cut from them are private and never committed: these tests run on
 * synthetic signals and on the committed JSON. The checks that need the bank WAVs skip when they are absent.
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { chooseLayers, hashSeed, LAYERS, mulberry32, naturalBreaks } from '../human-percussion-lab/meinl-hand-drum-001/lib/layers.ts';
import { bankFingerprint, buildBank, cutSample, fadeIn, fadeOut, verifyBankFiles, type BankFile } from '../human-percussion-lab/meinl-hand-drum-001/lib/bank.ts';
import { encodeWav, parseWav, toMonoFloat } from '../human-percussion-lab/meinl-hand-drum-001/lib/wav.ts';
import { detectOnsets } from '../human-percussion-lab/meinl-hand-drum-001/lib/onsets.ts';
import { measureStroke, strokeContext } from '../human-percussion-lab/meinl-hand-drum-001/lib/features.ts';
import type { Stroke } from '../human-percussion-lab/meinl-hand-drum-001/lib/analysis.ts';
import { articulationOf, exclusionReasons, tailClass } from '../human-percussion-lab/meinl-hand-drum-001/lib/classify.ts';
import { buildPlan, type BankPlan, type StrokeAnalysisFile } from '../human-percussion-lab/meinl-hand-drum-001/lib/plan.ts';
import { compile, DAMPING_PRESETS, DEFAULTS, formatPosition, gateFraction, PPQ, SCORE_SCHEMA, type NoteTuple, type Score } from '../human-percussion-lab/meinl-hand-drum-001/lib/instrument.ts';
import { ENSEMBLE_SCHEMA, ensembleProject, type Ensemble } from '../human-percussion-lab/meinl-hand-drum-001/lib/ensemble.ts';
import { decide, decideAll, trainCentroids, transcribe, TRANSCRIBE, velocityFor, type Centroids, type PerformanceEvent } from '../human-percussion-lab/meinl-hand-drum-001/lib/transcribe.ts';
import { INSTRUMENT_DIR, loadSourceManifest } from '../human-percussion-lab/meinl-hand-drum-001/lib/sources.ts';
import { prepare } from '../human-percussion-lab/meinl-hand-drum-001/perform.ts';
import { checkRelease, packageEntries, readZip, storeZip, verifyPackage, type Release } from '../human-percussion-lab/meinl-hand-drum-001/package.ts';
import { runCommand } from '../src/pipeline.ts';
import { createAudioProcessor } from '../src/render/index.ts';

const SR = 44100;
const FINGERPRINT = 'ebdda3fdb8dc31dffb71c9defdfdcb5a91fd6c0f4370a465ff97912c88d82e6d';
const lab = (path: string) => join(INSTRUMENT_DIR, path);
const json = <T>(path: string): T => JSON.parse(readFileSync(lab(path), 'utf8')) as T;
const BANK = json<BankFile>('bank/bank.json');
const round = (v: number, d: number) => Math.round(v * 10 ** d) / 10 ** d;
const score = (notes: NoteTuple[], extra: Partial<Score> = {}): Score => ({ schema: SCORE_SCHEMA, title: 'test', bpm: 120, notes, ...extra });
const TPS = (PPQ * 120) / 60; // ticks per second at 120 BPM

// ---------------------------------------------------------------------------------------------------------------
// synthetic strokes: a 3 ms broadband contact click and a decaying 123 Hz head ring over a -71 dBFS noise floor

function noise(seconds: number, seed = 9): Float64Array {
  const rnd = mulberry32(seed), x = new Float64Array(Math.round(seconds * SR));
  for (let i = 0; i < x.length; i++) x[i] = (rnd() * 2 - 1) * 5e-4;
  return x;
}
function addStroke(x: Float64Array, at: number, amp: number, o: { tau?: number; f0?: number; click?: number; seed?: number } = {}) {
  const { tau = 0.15, f0 = 123, click = 0.6, seed = at } = o, rnd = mulberry32(seed);
  for (let i = 0; at + i < x.length; i++) {
    const t = i / SR;
    let v = amp * Math.exp(-t / tau) * Math.sin(2 * Math.PI * f0 * t);
    if (i < 0.003 * SR) v += amp * click * (rnd() * 2 - 1) * Math.exp(-t / 0.001);
    x[at + i] = x[at + i]! + v;
  }
}
const pcm = (x: Float64Array) => Int16Array.from(x, v => Math.max(-32768, Math.min(32767, Math.round(v * 32768))));

test('onsets: one per synthetic stroke, on its first transient sample, soft or hard', () => {
  const x = noise(2.6), truth = [0.25, 0.8, 1.35, 1.9].map(s => Math.round(s * SR));
  [0.05, 0.2, 0.5, 0.1].forEach((amp, i) => addStroke(x, truth[i]!, amp));
  const { onsets } = detectOnsets(x, SR);
  assert.equal(onsets.length, truth.length, `found ${onsets.map(o => o.sample).join(', ')}`);
  onsets.forEach((o, i) => assert.ok(Math.abs(o.sample - truth[i]!) <= 0.001 * SR, `onset ${o.sample} vs ${truth[i]}`));
  assert.deepEqual(detectOnsets(x, SR), detectOnsets(x, SR));
});

test('stroke measurements: pitch, decay, ring end, masking and head excitation follow the synthetic stroke', () => {
  const x = noise(3), at = Math.round(0.1 * SR);
  addStroke(x, at, 0.3, { tau: 0.15 });
  const f = measureStroke(strokeContext(x, pcm(x), SR, -70.8), at, null);
  assert.ok(Math.abs(f.fundamentalHz - 123) < 1.5, `f0 ${f.fundamentalHz}`);
  const t60 = 60 / ((20 / Math.LN10) / 0.15) * 1000; // 1036 ms for an exp(-t / 0.15 s) envelope
  assert.ok(f.t60Ms !== null && Math.abs(f.t60Ms - t60) < 0.05 * t60, `T60 ${f.t60Ms} vs ${t60}`);
  assert.ok(f.decay20Ms !== null && f.decay20Ms > 300 && f.decay20Ms < 420, `decay20 ${f.decay20Ms}`);
  assert.ok(f.naturalEndMs > 850 && f.naturalEndMs < 1000, `natural end ${f.naturalEndMs}`);
  assert.equal(f.truncatedByNextDb, null);
  assert.equal(f.clipped, 0);
  assert.ok(f.peakDbfs > -11 && f.peakDbfs < -9, `peak ${f.peakDbfs}`);
  assert.ok(f.maskingDb < -40, `masking ${f.maskingDb}`);
  assert.ok(f.lowGainDb > 30, `low-band gain ${f.lowGainDb}`);
  // spectral character: the contact click is what makes an attack bright
  const y = noise(3);
  addStroke(y, at, 0.3, { tau: 0.15, click: 0 });
  const dark = measureStroke(strokeContext(y, pcm(y), SR, -70.8), at, null);
  assert.ok(f.highRatioDb > dark.highRatioDb + 3, `${f.highRatioDb} vs ${dark.highRatioDb}`);
  assert.ok(f.transientCentroidHz > dark.transientCentroidHz, `${f.transientCentroidHz} vs ${dark.transientCentroidHz}`);
});

// ---------------------------------------------------------------------------------------------------------------
// classification rules

const STROKE: Stroke = {
  index: 0, strengthDb: 0, riseDb: 20, onset: 1000, nextOnset: null, gapMs: null, peakDbfs: -10, peakOffsetMs: 2, attackMs: 3,
  loudnessDb: -20, energyDb: -20, crestDb: 15, clipped: 0, transientCentroidHz: 800, bodyCentroidHz: 300, highRatioDb: -15,
  fundamentalHz: 123, fundamentalDb: -3, thirdDb: -20, toneDb: -15, decay20Ms: 200, decay40Ms: 500, t60Ms: 900, naturalEndMs: 1000,
  truncatedByNextDb: null, preRollDb: -70, maskingDb: -50, lowGainDb: 30,
};
const s = (o: Partial<Stroke>): Stroke => ({ ...STROKE, ...o });

test('classification: articulation families and every exclusion reason come from measured thresholds', () => {
  assert.deepEqual(exclusionReasons('center', STROKE), []);
  assert.match(exclusionReasons('center', s({ clipped: 3 })).join(), /clipped \(3 samples at full scale\)/);
  assert.match(exclusionReasons('center', s({ peakDbfs: -45 })).join(), /faint/);
  assert.match(exclusionReasons('center', s({ fundamentalHz: 200 })).join(), /not the drum/);
  assert.match(exclusionReasons('center', s({ lowGainDb: 5 })).join(), /does not excite the head/);
  assert.deepEqual(exclusionReasons('body', s({ lowGainDb: 5 })), []); // body knocks need not excite the head
  assert.match(exclusionReasons('center', s({ maskingDb: -15 })).join(), /masked by the previous ring/);
  assert.deepEqual(exclusionReasons('slap', s({ maskingDb: -15 })), []); // slaps were recorded in fast patterns
  assert.match(exclusionReasons('center', s({ truncatedByNextDb: -15, nextOnset: 9000 })).join(), /ring cut by the next stroke/);
  assert.deepEqual(exclusionReasons('mute', s({ truncatedByNextDb: -15, nextOnset: 9000 })), []);
  assert.match(exclusionReasons('mute', s({ truncatedByNextDb: -8, nextOnset: 9000 })).join(), /decay cut by the next stroke/);
  assert.match(exclusionReasons('mute', s({ gapMs: 40 })).join(), /next stroke after 40 ms/);
  assert.match(exclusionReasons('edge', s({ naturalEndMs: 100 })).join(), /no ring/);
  assert.deepEqual([null, -45, -35, -25, -10].map(cut => tailClass(s({ truncatedByNextDb: cut }))), ['complete', 'complete', 'long', 'shortened', 'choked']);
  assert.equal(articulationOf('edge', s({ toneDb: -2 })), 'edge-ring');
  assert.equal(articulationOf('edge', STROKE), 'edge');
  assert.equal(articulationOf('muted', s({ fundamentalHz: 135 })), 'mute-press');
  assert.equal(articulationOf('muted', s({ fundamentalHz: 127 })), 'mute');
  assert.equal(articulationOf('body', s({ highRatioDb: -5, transientCentroidHz: 1500, decay20Ms: 60 })), 'body');
  assert.equal(articulationOf('body', s({ highRatioDb: -5, transientCentroidHz: 1500, decay20Ms: 120 })), 'body-open');
  assert.equal(articulationOf('body', s({ highRatioDb: -20, toneDb: 0 })), 'body-ring');
  assert.equal(articulationOf('body', s({ highRatioDb: -20 })), null);
  assert.equal(articulationOf('rolls', STROKE), 'roll');
  assert.equal(articulationOf('grooves', STROKE), null); // phrases are measured, never cut into samples
});

// ---------------------------------------------------------------------------------------------------------------
// velocity layers and round-robin generator

test('velocity layers: optimal natural breaks, at least two strokes per layer, a layer only where strokes were played', () => {
  assert.deepEqual(naturalBreaks([1, 2, 3, 10, 11, 12], 2), [0, 3]);
  assert.deepEqual(naturalBreaks([0, 0, 0, 100], 2, 2), [0, 2]); // a lone stroke may not form a layer
  assert.throws(() => naturalBreaks([1, 2, 3], 2, 2), RangeError);
  assert.equal(chooseLayers([-30, -28, -26, -24]).k, 1);
  const two = chooseLayers([-40, -39, -38, -20, -19, -18]);
  assert.deepEqual([two.k, two.starts], [2, [0, 3]]);
  const many = chooseLayers(Array.from({ length: 23 }, (_, i) => -30 + i * 0.3)); // 23 strokes within 7 dB
  assert.equal(many.k, Math.ceil(23 / (2 * LAYERS.roundRobinCap))); // enough layers to use the recorded variety
  const spread = chooseLayers(Array.from({ length: 12 }, (_, i) => -100 + i * 9));
  assert.equal(spread.k, LAYERS.maxLayers);
  assert.match(spread.rule, /tightest/);
  assert.equal(chooseLayers([-20]).rule, 'single stroke');
  for (const c of [two, many, spread]) assert.ok(c.sizes.every(n => n >= LAYERS.minPerLayer));
});

test('seeded generators: FNV-1a seeds and mulberry32 streams are fixed', () => {
  assert.equal(hashSeed(''), 0x811c9dc5);
  assert.equal(hashSeed('a'), 0xe40c292c);
  const a = mulberry32(42), b = mulberry32(42), xs = Array.from({ length: 1000 }, () => a());
  assert.deepEqual(xs, Array.from({ length: 1000 }, () => b()));
  assert.ok(xs.every(v => v >= 0 && v < 1));
  assert.ok(Math.abs(xs.reduce((t, v) => t + v, 0) / xs.length - 0.5) < 0.03);
});

// ---------------------------------------------------------------------------------------------------------------
// extraction

test('extraction: DC removed, unity gain between smoothstep fades, never normalised, PCM16 clamped', () => {
  assert.ok(fadeIn(0, 66) > 0 && fadeIn(65, 66) < 1);
  for (let i = 1; i < 66; i++) assert.ok(fadeIn(i, 66) > fadeIn(i - 1, 66));
  for (let i = 0; i < 66; i++) assert.equal(fadeOut(i, 66), fadeIn(65 - i, 66));
  const src = new Int16Array(1000).fill(1100);
  const cut = cutSample(src, 100 * src.length, src.length, { start: 100, end: 900, fadeIn: 66, fadeOut: 200 });
  assert.equal(cut.samples.length, 800);
  assert.ok(cut.samples.slice(66, 600).every(v => v === 1000)); // 1100 minus the DC of 100, unity gain
  assert.equal(cut.samples[0], Math.round(1000 * fadeIn(0, 66)));
  assert.equal(cut.samples[799], Math.round(1000 * fadeOut(199, 200)));
  assert.equal(cut.peak, 1000); // a quiet stroke stays quiet
  const loud = cutSample(new Int16Array(10).fill(32767), -17 * 10, 10, { start: 0, end: 10, fadeIn: 0, fadeOut: 0 });
  assert.ok(loud.samples.every(v => v === 32767));
  assert.throws(() => cutSample(src, 0, 1000, { start: -1, end: 10, fadeIn: 0, fadeOut: 0 }), RangeError);
  assert.throws(() => cutSample(src, 0, 1000, { start: 0, end: 10, fadeIn: 6, fadeOut: 6 }), RangeError);
});

test('canonical PCM16 WAV: 44-byte header, exact round trip', () => {
  const samples = Int16Array.from({ length: 300 }, (_, i) => ((i * 7919) % 65536) - 32768);
  const bytes = encodeWav({ sampleRate: SR, channels: 1, frames: 300, samples });
  assert.equal(bytes.length, 44 + 600);
  const back = parseWav(bytes);
  assert.deepEqual([back.sampleRate, back.channels, back.frames], [SR, 1, 300]);
  assert.deepEqual([...back.samples], [...samples]);
  const float = Buffer.from(bytes); float.writeUInt16LE(3, 20);
  assert.throws(() => parseWav(float), /PCM16 required/);
});

test('bank build: byte-identical WAVs and fingerprint from the same plan and sources', () => {
  const x = noise(1.2, 3);
  addStroke(x, 4410, 0.4); addStroke(x, 26460, 0.1);
  const source = encodeWav({ sampleRate: SR, channels: 1, frames: x.length, samples: pcm(x) });
  const measured = (loudnessDb: number) => ({ loudnessDb, peakDbfs: 0, attackMs: 1, crestDb: 10, transientCentroidHz: 900, highRatioDb: -12, fundamentalHz: 123, toneDominanceDb: -10, decay20Ms: 300, t60Ms: 1000, naturalEndMs: 400, maskingDb: -50, cutAtDb: null });
  const plan = {
    instrument: 'synthetic', referenceF0Hz: 123, extract: { sampleRate: SR },
    samples: [
      { name: 'center-1a', articulation: 'center', layer: 1, rr: 0, source: 'fixture', onset: 26460, start: 26372, end: 44000, fadeIn: 66, fadeOut: 4410, tail: 'complete', tuningRatio: 1, measured: measured(-30) },
      { name: 'center-2a', articulation: 'center', layer: 2, rr: 0, source: 'fixture', onset: 4410, start: 4322, end: 26240, fadeIn: 66, fadeOut: 4410, tail: 'long', tuningRatio: 1, measured: measured(-18) },
    ],
    articulations: [{ name: 'center', source: 'fixture', description: 'synthetic', open: true, layers: [{ layer: 1, loudnessDb: [-30, -30], samples: ['center-1a'] }, { layer: 2, loudnessDb: [-18, -18], samples: ['center-2a'] }] }],
  } as unknown as BankPlan;
  const a = buildBank(plan, new Map([['fixture', source]])), b = buildBank(plan, new Map([['fixture', source]]));
  assert.deepEqual(a.bank, b.bank);
  for (const [file, bytes] of a.files) assert.ok(bytes.equals(b.files.get(file)!));
  assert.equal(a.bank.fingerprint, bankFingerprint(a.bank.samples));
  assert.deepEqual(a.kit.samples, [{ name: 'center-1a', pitch: 0, file: 'samples/center-1a.wav' }, { name: 'center-2a', pitch: 1, file: 'samples/center-2a.wav' }]);
  assert.deepEqual(a.bank.articulations[0]!.loudnessDb, [-30, -18]);
  const soft = a.bank.samples[0]!, hard = a.bank.samples[1]!;
  assert.deepEqual([soft.frames, soft.onsetFrame, soft.bytes], [44000 - 26372, 88, 44 + 2 * (44000 - 26372)]);
  assert.ok(hard.peakDbfs - soft.peakDbfs > 10, 'the recorded dynamic difference survives the cut');
});

// ---------------------------------------------------------------------------------------------------------------
// committed analysis, plan and bank

test('the committed bank plan is exactly what the committed stroke analysis gives', () => {
  const plan = buildPlan(json<StrokeAnalysisFile>('analysis/strokes.json'));
  assert.equal(JSON.stringify(plan, null, 1) + '\n', readFileSync(lab('bank-plan.json'), 'utf8'));
});

test('second-stroke rule: a contact that adds energy to the ring excludes the sample, a faint tick only ranks it lower', () => {
  const analysis = json<StrokeAnalysisFile>('analysis/strokes.json'), plan = buildPlan(analysis);
  const victim = plan.samples.find(x => x.name === 'center-2a')!;
  const decisionAt = (p: BankPlan) => p.decisions.find(d => d.source === victim.source && d.onset === victim.onset)!;
  const withContact = (maskingDb: number) => {
    const copy = structuredClone(analysis);
    copy.sources.find(x => x.id === victim.source)!.secondary.push({ sample: victim.onset + 4410, maskingDb, lowGainDb: 3, strengthDb: 40, insideStroke: null });
    return buildPlan(copy);
  };
  const second = withContact(-2); // the 50 ms after the contact are 2 dB louder than the 20 ms before it
  assert.equal(decisionAt(second).status, 'excluded');
  assert.match(decisionAt(second).reasons[0]!, /^second stroke 100 ms into the sample \(adds 2\.0 dB to the ring\)/);
  assert.ok(!second.samples.some(x => x.source === victim.source && x.onset === victim.onset));
  const tick = decisionAt(withContact(3)); // buried 3 dB under the ring it falls into
  assert.notEqual(tick.status, 'excluded');
  assert.equal(tick.score, round(decisionAt(plan).score! + 4, 3));
});

test('the committed bank: articulation map, layers and kit agree with the plan; one fingerprint pins every WAV', () => {
  const plan = json<BankPlan>('bank-plan.json'), kit = json<{ formatVersion: number; samples: unknown[] }>('bank/kit.json');
  assert.equal(BANK.fingerprint, FINGERPRINT);
  assert.equal(bankFingerprint(BANK.samples), BANK.fingerprint);
  assert.equal(BANK.samples.length, plan.samples.length);
  assert.ok(BANK.samples.length <= 128);
  assert.deepEqual(kit, { formatVersion: 1, samples: BANK.samples.map(x => ({ name: x.name, pitch: x.pitch, file: x.file })) });
  BANK.samples.forEach((x, i) => {
    const p = plan.samples[i]!;
    assert.deepEqual([x.name, x.articulation, x.layer, x.rr, x.pitch, x.file], [p.name, p.articulation, p.layer, p.rr, i, `samples/${p.name}.wav`]);
    assert.deepEqual(x.source, { id: p.source, start: p.start, end: p.end, onset: p.onset });
    assert.deepEqual([x.frames, x.onsetFrame, x.bytes, x.tuningRatio, x.loudnessDb], [p.end - p.start, p.onset - p.start, 44 + 2 * (p.end - p.start), p.tuningRatio, p.measured.loudnessDb]);
  });
  const sources = new Set(loadSourceManifest().sources.map(x => x.id));
  assert.ok(BANK.samples.every(x => sources.has(x.source.id)));
  for (const a of BANK.articulations) {
    const members = BANK.samples.filter(x => x.articulation === a.name);
    assert.deepEqual(a.loudnessDb, [Math.min(...members.map(x => x.loudnessDb)), Math.max(...members.map(x => x.loudnessDb))]);
    assert.equal(a.layers.reduce((t, l) => t + l.samples.length, 0), members.length);
    a.layers.forEach((l, k) => {
      assert.equal(l.layer, k + 1);
      assert.ok(l.samples.length >= 1 && l.samples.length <= LAYERS.roundRobinCap);
      const levels = l.samples.map(n => BANK.samples.find(x => x.name === n)!).map(x => { assert.equal(x.articulation, a.name); assert.equal(x.layer, l.layer); return x.loudnessDb; });
      assert.deepEqual(l.loudnessDb, [Math.min(...levels), Math.max(...levels)]);
      if (k) assert.ok(l.loudnessDb[0] > a.layers[k - 1]!.loudnessDb[1], `${a.name} layers overlap`);
    });
  }
  // the recorded dynamics are kept: the center strokes span 30 dB, and no two samples share one peak level by design
  const center = BANK.articulations.find(a => a.name === 'center')!;
  assert.ok(center.loudnessDb[1] - center.loudnessDb[0] > 25);
  assert.ok(new Set(BANK.samples.map(x => x.peakDbfs)).size > 90);
  assert.deepEqual(BANK.articulations.map(a => a.name), ['center', 'edge', 'edge-ring', 'mute', 'mute-press', 'slap', 'body', 'body-open', 'body-ring', 'roll', 'roll-swell']);
});

const bankDir = lab('bank');
const wavsPresent = existsSync(join(bankDir, 'samples'));
test('the local bank WAVs match bank.json byte for byte', { skip: !wavsPresent && 'bank WAVs are cut locally from the private recordings (build-bank.ts)' }, () => {
  const check = verifyBankFiles(bankDir, BANK);
  assert.deepEqual([check.present, check.missing, check.mismatched], [BANK.samples.length, [], []]);
});

// ---------------------------------------------------------------------------------------------------------------
// version 1.0.0: the frozen record and the importable package

test('v1.0.0 is frozen: release.json pins every file of the instrument', () => {
  const release = json<Release>('release.json');
  assert.deepEqual([release.version, release.status, release.package], ['1.0.0', 'frozen', 'meinl-hand-drum-001-v1.0.0.zip']);
  assert.deepEqual(release.bank, { fingerprint: BANK.fingerprint, samples: 114, articulations: 11, seconds: 65.5, sampleRate: 44100 });
  assert.deepEqual(checkRelease(release), []);
});

test('the v1.0.0 package: deterministic, complete, and refused when anything is changed or added', { skip: !wavsPresent && 'bank WAVs are cut locally from the private recordings (build-bank.ts)' }, () => {
  const release = json<Release>('release.json'), entries = packageEntries(release);
  const zip = storeZip(entries);
  assert.ok(zip.equals(storeZip(packageEntries(release))));
  assert.deepEqual(readZip(zip).map(e => e.name), entries.map(e => e.name));
  const ok = verifyPackage(zip);
  assert.deepEqual([ok.problems, ok.entries], [[], Object.keys(release.files).length + 1 + BANK.samples.length]);
  const flipped = entries.map(e => (e.name.endsWith('/center-1a.wav') ? { name: e.name, data: Buffer.from(e.data.map((v, i) => (i === 100 ? v ^ 1 : v))) } : e));
  assert.deepEqual(verifyPackage(storeZip(flipped)).problems, ['human-percussion-lab/meinl-hand-drum-001/bank/samples/center-1a.wav: hash differs']);
  const stray = verifyPackage(storeZip([...entries, { name: 'human-percussion-lab/meinl-hand-drum-001/stray.txt', data: Buffer.from('x') }]));
  assert.deepEqual(stray.problems, ['human-percussion-lab/meinl-hand-drum-001/stray.txt: not part of the release']);
});

// ---------------------------------------------------------------------------------------------------------------
// the instrument

test('velocity is a loudness target: the layer recorded at that loudness, trimmed to it; nothing above the hardest stroke', () => {
  const center = BANK.articulations.find(a => a.name === 'center')!;
  const r = compile(score([[0, 0, 'center', 1], [2, 0, 'center', 0.5], [4, 0, 'center', 0.25], [6, 0, 'center', 0.01]]), BANK);
  const boundaries = center.layers.slice(0, -1).map((l, i) => (l.loudnessDb[1] + center.layers[i + 1]!.loudnessDb[0]) / 2);
  r.notes.forEach((n, i) => {
    const v = [1, 0.5, 0.25, 0.01][i]!, target = center.loudnessDb[1] + DEFAULTS.dynamicRangeDb * (v - 1);
    const sample = BANK.samples.find(x => x.name === n.sample)!;
    assert.equal(n.targetDb, round(target, 2));
    assert.equal(n.layer, 1 + boundaries.filter(b => target >= b).length);
    assert.deepEqual([sample.articulation, sample.layer], ['center', n.layer]);
    assert.ok(Math.abs(n.gainDb - (target - sample.loudnessDb)) < 0.006);
    assert.ok(n.gainDb <= DEFAULTS.headroomDb + 1e-9 && n.shortfallDb === 0);
    assert.equal(n.engine.velocity, round(10 ** ((n.gainDb - DEFAULTS.headroomDb) / 20), 6));
  });
  assert.ok(r.notes[3]!.gainDb < -5, 'below the softest recording the softest stroke is attenuated');
  assert.deepEqual(r.track.mix, { gainDb: DEFAULTS.headroomDb + DEFAULTS.level, pan: 0 });
  assert.deepEqual(r.track.instrument, { type: 'drumkit', kit: 'assets/meinl-hand-drum-001/kit.json' });
  assert.deepEqual(r.warnings, []);
});

test('round robin: seeded, never the same sample twice in a row, one stream per articulation', () => {
  const notes = Array.from({ length: 24 }, (_, i): NoteTuple => [i * 0.5, 0, 'center', 0.7]);
  const a = compile(score(notes), BANK), seq = a.notes.map(n => n.sample);
  seq.slice(1).forEach((name, i) => assert.notEqual(name, seq[i]));
  assert.ok(new Set(seq).size >= 3);
  const withSlaps = compile(score([...notes, ...notes.map(([t]): NoteTuple => [t + 0.25, 0, 'slap', 0.8])]), BANK);
  assert.deepEqual(withSlaps.notes.filter(n => n.articulation === 'center').map(n => n.sample), seq);
  assert.notDeepEqual(compile(score(notes, { seed: 2 }), BANK).notes.map(n => n.sample), seq);
  assert.deepEqual(compile(score(notes), BANK), a);
});

test('the hand on the head: strokes damp what rings, muted strokes faster; shell strokes and ring:true are exempt; damp stops all', () => {
  const r = compile(score([
    [0, 0, 'center', 0.8], [1, 0, 'center', 0.8], [2, 0, 'mute', 0.6], [4, 0, 'center', 0.8], [4.25, 0, 'body-ring', 0.8],
    [4.5, 0, 'center', 0.6, { ring: true }], [5, 0, 'center', 0.5], [6, 0, 'damp', 0, { release: 0.2 }],
  ]), BANK);
  const by = r.notes.map(n => [n.articulation, n.dampedBy, n.releaseSeconds]);
  assert.deepEqual(by, [
    ['center', 'center', DAMPING_PRESETS.natural.open], ['center', 'mute', DAMPING_PRESETS.natural.mute], ['mute', null, null],
    ['center', 'center', DAMPING_PRESETS.natural.open], ['body-ring', null, null], ['center', 'damp', 0.2], ['center', 'damp', 0.2],
  ]);
  const [first, second] = r.notes;
  assert.equal(first!.gateTicks, PPQ - first!.triggerTick); // damped where the next hand lands
  assert.deepEqual(first!.engine.envelope, { attackSeconds: 0.0002, releaseSeconds: 0.09 });
  assert.equal(first!.engine.gate, gateFraction(first!.gateTicks!));
  assert.equal(second!.gateTicks, 2 * PPQ - second!.triggerTick);
  const open = compile(score([[0, 0, 'center', 0.8], [1, 0, 'center', 0.8]], { damping: 'open' }), BANK);
  assert.equal(open.notes[0]!.dampedBy, null);
  const tight = compile(score([[0, 0, 'center', 0.8], [4, 0, 'center', 0.8], [4.5, 0, 'mute', 0.5]], { damping: 'tight' }), BANK);
  assert.deepEqual(tight.notes.map(n => [n.dampedBy, n.releaseSeconds]), [['ring cap', DEFAULTS.ringRelease], ['mute', DAMPING_PRESETS.tight.mute], [null, null]]);
  assert.equal(tight.notes[0]!.gateTicks, Math.round(0.6 * TPS) - tight.notes[0]!.triggerTick);
  const held = compile(score([[0, 1, 'center', 0.8]]), BANK);
  assert.deepEqual([held.notes[0]!.dampedBy, held.notes[0]!.releaseSeconds], ['length', DEFAULTS.release]);
});

test('rolls and flams: alternating hands, crescendo, accelerando, landing on the accent', () => {
  const r = compile(score([[0, 2, 'roll', 0.3, { to: 0.9, rate: 0.25, rateTo: 0.0625 }], [2, 0, 'center', 1, { flam: 20 }]]), BANK);
  const roll = r.notes.filter(n => n.articulation === 'roll'), gaps = roll.slice(1).map((n, i) => n.tick - roll[i]!.tick);
  const jitter = Math.ceil(2 * DEFAULTS.rollJitterMs * TPS / 1000);
  assert.ok(Math.abs(gaps[0]! - 0.25 * PPQ) <= jitter, `first gap ${gaps[0]}`);
  assert.ok(gaps.at(-1)! < 0.1 * PPQ, `last gap ${gaps.at(-1)}`);
  assert.ok(roll.at(-1)!.velocity - roll[0]!.velocity > 0.4);
  const line = (n: (typeof roll)[number]) => 0.3 + 0.6 * (n.tick / PPQ) / 2;
  roll.forEach((n, i) => assert.ok(Math.abs(n.velocity - (line(n) - (i % 2 ? DEFAULTS.weakHandDb / DEFAULTS.dynamicRangeDb : 0))) < 0.01, `stroke ${i}`));
  assert.ok(roll.every(n => n.rate === BANK.samples.find(x => x.name === n.sample)!.tuningRatio), 'the ROLLS session is retuned to the reference pitch');
  const [grace, accent] = r.notes.filter(n => n.articulation === 'center');
  assert.equal(accent!.tick - grace!.tick, Math.round(0.02 * TPS));
  assert.equal(grace!.velocity, round(1 - DEFAULTS.graceDropDb / DEFAULTS.dynamicRangeDb, 4));
  assert.deepEqual(r.warnings, []);
});

test('roll strokes alone warn that their recording stops short; a roll that lands on an accent does not', () => {
  const lone = compile(score([[0, 0, 'roll', 0.6], [4, 0, 'center', 0.8]]), BANK);
  assert.ok(lone.warnings.some(w => /1 roll stroke\(s\) are followed by more silence/.test(w)), lone.warnings.join('\n'));
  const landed = compile(score([[0, 1, 'roll', 0.4, { to: 0.8 }], [1, 0, 'center', 0.9]]), BANK);
  assert.deepEqual(landed.warnings, []);
});

test('timing: positions and gates are exact engine fractions; a stroke on the first tick starts inside its pre-roll', () => {
  assert.equal(formatPosition(0, 4), '1:1');
  assert.equal(formatPosition(4 * PPQ + PPQ / 2, 4), '2:1+1/8');
  assert.equal(formatPosition(2 * PPQ + 1, 4), '1:3+1/3840');
  assert.equal(formatPosition(3 * PPQ, 3), '2:1');
  assert.equal(gateFraction(PPQ), '1/4');
  assert.equal(gateFraction(1), '1/3840');
  assert.equal(gateFraction(10007), '125/48'); // a prime tick count is rounded to 16 ticks to fit four digits
  for (let t = 1; t < 40000; t += 7) {
    const [n, d] = gateFraction(t).split('/').map(Number);
    assert.ok(n! <= 9999 && d! <= 9999 && Math.abs((n! / d!) * 4 * PPQ - t) <= 8, `${t} -> ${gateFraction(t)}`);
  }
  const r = compile(score([[0, 0, 'center', 0.8], [1, 0, 'roll', 0.5]]), BANK);
  const first = r.notes[0]!, sample = BANK.samples.find(x => x.name === first.sample)!;
  assert.deepEqual([first.triggerTick, first.engine.start], [0, '1:1']);
  assert.ok(Math.abs((first.engine.offsetSeconds as number) - sample.onsetFrame / SR) <= 1 / TPS);
  assert.equal(r.notes[1]!.engine.playbackRate, BANK.samples.find(x => x.name === r.notes[1]!.sample)!.tuningRatio);
});

test('tuning, aliases, swells and input errors', () => {
  const tuned = compile(score([[0, 0, 'center', 0.8], [1, 0, 'roll', 0.5, { tune: 1 }]], { tune: -2 }), BANK);
  const ratio = (name: string) => BANK.samples.find(x => x.name === name)!.tuningRatio;
  assert.equal(tuned.notes[0]!.rate, round(2 ** (-2 / 12) * ratio(tuned.notes[0]!.sample), 6));
  assert.equal(tuned.notes[1]!.rate, round(2 ** (-1 / 12) * ratio(tuned.notes[1]!.sample), 6));
  assert.match(compile(score([[0, 0, 'center', 0.8]], { tune: 5 }), BANK).warnings.join(), /beyond \+-3/);
  const aliases = compile(score([[0, 0, 'tone', 0.8], [1, 0, 'knock', 0.5], [2, 0, 'press', 0.7], [3, 0, 'open', 0.7]]), BANK);
  assert.deepEqual(aliases.notes.map(n => n.articulation), ['edge-ring', 'body', 'mute-press', 'center']);
  const swell = compile(score([[8, 0, 'swell', 1]]), BANK).notes[0]!, phrase = BANK.samples.find(x => x.name === 'roll-swell')!;
  assert.equal(swell.tick, 8 * PPQ); // the score names where the swell lands, not where it starts
  assert.equal(swell.triggerTick, 8 * PPQ - Math.round((phrase.landingSeconds! / phrase.tuningRatio) * TPS));
  assert.match(compile(score([[4, 0, 'swell', 1]]), BANK).warnings.join(), /starts before the score/);
  assert.throws(() => compile(score([[0, 0, 'rim', 0.8]]), BANK), /unknown articulation "rim"/);
  assert.throws(() => compile(score([[0, 0, 'center', 0]]), BANK), /velocity 0 outside/);
  assert.throws(() => compile(score([[0, 0, 'center', 1.2]]), BANK), /outside \(0, 1\]/);
  assert.throws(() => compile(score([], { bpm: 10 }), BANK), /bpm/);
  assert.throws(() => compile({ ...score([]), schema: 'other' }, BANK), /schema/);
  assert.throws(() => compile(score([], { parts: [{ at: 0, repeat: 2, notes: [] }] }), BANK), /no "every"/);
  assert.throws(() => compile(score([], { level: 7 }), BANK), /may not exceed \+12 dB/);
});

test('humanizing is seeded: the same seed plays the same performance', () => {
  const notes = Array.from({ length: 16 }, (_, i): NoteTuple => [i * 0.25, 0, i % 4 ? 'mute' : 'slap', 0.7]);
  const h = { humanize: { timingMs: 6, velocity: 0.04 } };
  const a = compile(score(notes, h), BANK);
  assert.deepEqual(compile(score(notes, h), BANK), a);
  assert.notDeepEqual(compile(score(notes, { ...h, seed: 3 }), BANK).notes.map(n => n.tick), a.notes.map(n => n.tick));
  assert.ok(a.notes.every((n, i) => Math.abs(n.tick - i * PPQ / 4) <= Math.ceil(6 * TPS / 1000)));
});

test('ensembles: one drumkit track per part, shared length, native tracks passed through, limits enforced', () => {
  const e: Ensemble = {
    schema: ENSEMBLE_SCHEMA, title: 'pair', bpm: 100, seed: 4,
    drums: [{ id: 'low', tune: -3, notes: [[0, 0, 'center', 0.8]] }, { id: 'high', tune: 3, notes: [[0, 0, 'slap', 0.8], [9, 0, 'slap', 0.9]] }],
    tracks: [{ id: 'other', instrument: { type: 'sampler', sample: 'assets/x.wav' }, clips: [], patterns: [] }],
  };
  const { project } = ensembleProject(e, BANK);
  assert.deepEqual(project.tracks.map(t => t.id), ['low', 'high', 'other']);
  assert.equal(project.bars, 3);
  for (const t of project.tracks.slice(0, 2)) assert.equal((t.patterns as { bars: number }[])[0]!.bars, 3);
  assert.deepEqual(ensembleProject(e, BANK), ensembleProject(e, BANK));
  assert.throws(() => ensembleProject({ ...e, drums: [e.drums[0]!, e.drums[0]!] }, BANK), /duplicate part id/);
  assert.throws(() => ensembleProject({ ...e, drums: Array.from({ length: 16 }, (_, i) => ({ id: `d${i}`, notes: [[0, 0, 'center', 0.5]] as NoteTuple[] })) }, BANK), /at most 15/);
});

test('the four demos compile without warnings, deterministically, and the showcase plays every articulation', () => {
  const demos = ['01-dry-showcase', '02-latin-groove', '03-paleo-lab-ritual', '04-mataruido-hybrid'];
  for (const name of demos) {
    const e = json<Ensemble>(`demos/${name}.json`);
    const a = ensembleProject(e, BANK);
    assert.deepEqual(a.parts.flatMap(p => p.compiled.warnings), [], name);
    assert.deepEqual(JSON.stringify(ensembleProject(e, BANK).project), JSON.stringify(a.project), name);
    for (const asset of e.assets ?? []) assert.ok(existsSync(join(INSTRUMENT_DIR, '../..', asset.from)), `${name}: ${asset.from}`);
    if (name === demos[0]) {
      const used = new Set(a.parts.flatMap(p => Object.keys(p.compiled.stats.perArticulation)));
      assert.deepEqual([...used].sort(), BANK.articulations.map(x => x.name).sort());
    }
  }
});

// ---------------------------------------------------------------------------------------------------------------
// transcription (freestyle comparison)

const feat = (v: number[]) => ({ transientCentroidHz: 2 ** v[0]!, highRatioDb: v[1]!, bodyCentroidHz: 2 ** v[2]!, fundamentalDb: 0, toneDb: v[3]!, thirdDb: v[4]!, fundamentalHz: v[5]! });
const C: Centroids = {
  articulations: ['center', 'roll', 'slap'], scale: [1, 1, 1, 1, 1, 1], counts: [5, 5, 5],
  centers: [[10, -20, 8, -15, -20, 123], [10.5, -18, 8.2, -14, -19, 123], [12, -5, 9, -10, -15, 122]],
};
const near = (k: number, d = 0.1) => feat(C.centers[k]!.map((x, i) => (i === 0 ? x + d : x)));
const ev = (o: Partial<Omit<PerformanceEvent, 'loudnessDb'>>) => ({ sample: 0, kind: 'secondary' as const, clickDb: 10, lowDropDb: null, features: near(0), ...o });

test('transcription decisions: clean strokes, ghosts, muted strokes, silent damps and omissions', () => {
  assert.deepEqual([decide(ev({ kind: 'stroke' }), C).decision, decide(ev({ kind: 'stroke' }), C).articulation], ['stroke', 'center']);
  assert.match(decide(ev({ kind: 'stroke', features: near(0, 9) }), C).reason, /unlike any recorded articulation/);
  assert.deepEqual([decide(ev({ lowDropDb: -12, clickDb: 8 }), C).decision, decide(ev({ lowDropDb: -12, clickDb: 8 }), C).articulation], ['muted', 'mute']);
  assert.equal(decide(ev({ lowDropDb: -12, clickDb: 2 }), C).decision, 'damp');
  assert.equal(decide(ev({ lowDropDb: -3, clickDb: 2 }), C).decision, 'omitted');
  assert.deepEqual([decide(ev({ features: near(2) }), C).decision, decide(ev({ features: near(2) }), C).articulation], ['ghost', 'slap']);
  assert.equal(decide(ev({ features: near(1) }), C, new Set(['roll'])).articulation, 'center');
});

test('roll rule: a roll-like stroke followed by silence takes the nearest articulation recorded with its ring', () => {
  const roll = near(1), gap = (seconds: number) => decideAll([ev({ kind: 'stroke', features: roll }), ev({ kind: 'stroke', sample: Math.round(seconds * SR) })], C, SR)[0]!;
  assert.equal(gap(0.1).articulation, 'roll');
  const far = gap(TRANSCRIBE.rollMaxGapSeconds + 0.2);
  assert.equal(far.articulation, 'center');
  assert.match(far.reason, /nearest was roll, but 0\.35 s pass before the next stroke/);
  const last = decideAll([ev({ kind: 'stroke', features: roll }), ev({ sample: 2000, clickDb: 1 })], C, SR)[0]!;
  assert.match(last.reason, /nothing follows/);
});

test('velocity inversion and the transcribed score: the instrument asks for the loudness measured in the recording', () => {
  const center = BANK.articulations.find(a => a.name === 'center')!, max = center.loudnessDb[1];
  assert.deepEqual(velocityFor(BANK, 'center', max - 20), { velocity: 0.5, targetDb: max - 20, clampedDb: 0 });
  assert.equal(velocityFor(BANK, 'center', max + 3).clampedDb, 3);
  assert.ok(velocityFor(BANK, 'center', -80).clampedDb < 0);
  const events: PerformanceEvent[] = [
    { ...ev({ kind: 'stroke', sample: SR / 2 }), loudnessDb: -22.37 },
    { ...ev({ sample: SR, lowDropDb: -12, clickDb: 2 }), loudnessDb: -40 },
    { ...ev({ sample: 1.5 * SR, clickDb: 1 }), loudnessDb: -45 },
    { ...ev({ sample: 2 * SR, features: near(2) }), loudnessDb: -19.5 },
  ];
  const { score: s1, account } = transcribe(events, decideAll(events, C, SR), BANK, { sampleRate: SR, title: 'fixture' });
  assert.deepEqual(s1.notes, [[1, 0, 'center', velocityFor(BANK, 'center', -22.37).velocity], [2, 0, 'damp', 0], [4, 0, 'slap', velocityFor(BANK, 'slap', -19.5).velocity]]);
  assert.deepEqual(account.map(a => a.decision), ['stroke', 'damp', 'omitted', 'ghost']);
  assert.deepEqual([s1.bpm, s1.level, s1.damping, s1.seed, s1.schema], [TRANSCRIBE.bpm, TRANSCRIBE.levelDb, 'natural', 1, SCORE_SCHEMA]);
  const played = compile(s1, BANK).notes;
  assert.ok(Math.abs(played[0]!.targetDb - -22.37) < 0.01 && Math.abs(played[1]!.targetDb - -19.5) < 0.01);
});

test('the committed freestyle comparison is self-consistent: its score replays the transcription on this bank', () => {
  const metrics = json<{ transcription: { strokesPlayed: number; samplesUsed: number; decisions: Record<string, number>; warnings: string[] } }>('comparison/freestyle-metrics.json');
  const transcription = json<{ events: { decision: string }[] }>('comparison/freestyle-transcription.json');
  const s1 = json<Score>('comparison/freestyle-score.json');
  const r = compile(s1, BANK);
  assert.deepEqual(r.warnings, metrics.transcription.warnings);
  assert.equal(r.stats.strokes, metrics.transcription.strokesPlayed);
  assert.equal(r.stats.samplesUsed, metrics.transcription.samplesUsed);
  const tally: Record<string, number> = {};
  for (const e of transcription.events) tally[e.decision] = (tally[e.decision] ?? 0) + 1;
  assert.deepEqual(tally, metrics.transcription.decisions);
  const c = trainCentroids(BANK, json('analysis/strokes.json'));
  assert.equal(c.articulations.length, BANK.articulations.length - 1); // every articulation but the swell phrase
  assert.equal(c.counts.reduce((t, n) => t + n, 0), BANK.samples.length - 1);
});

// ---------------------------------------------------------------------------------------------------------------
// end to end through the DaemonV12 renderer (needs the local bank WAVs)

const processor = await createAudioProcessor({ env: process.env });
const renderSkip = !wavsPresent ? 'bank WAVs are cut locally from the private recordings (build-bank.ts)' : processor.diagnostic?.message ?? false;
test('rendered through DaemonV12: byte-identical repeats, the stroke where the score puts it, at the recorded level minus 8 dB', { skip: renderSkip }, async t => {
  const root = mkdtempSync(join(tmpdir(), 'meinl-hand-drum-'));
  t.after(() => rmSync(root, { recursive: true, force: true }));
  const input = score([[1, 0, 'center', 1], [3, 0, 'damp', 0]], { bars: 1 });
  const { project, report } = prepare(input, root);
  writeFileSync(join(root, 'project.json'), JSON.stringify(project));
  const hashes: string[] = [];
  let audio: Float64Array = new Float64Array(0);
  for (const out of ['a', 'b']) {
    const r = await runCommand('render', join(root, 'project.json'), { outDir: join(root, out), format: 'wav' });
    assert.equal(r.exitCode, 0, JSON.stringify(r.diagnostics));
    const bytes = readFileSync(r.result.artifacts.wav!);
    hashes.push(bytes.toString('base64'));
    audio = toMonoFloat(parseWav(bytes));
  }
  assert.equal(hashes[0], hashes[1]);
  const note = report.parts[0]!.notes[0]!, sample = BANK.samples.find(x => x.name === note.sample)!;
  let peak = 0;
  for (const v of audio) peak = Math.max(peak, Math.abs(v));
  const first = audio.findIndex(v => Math.abs(v) > 0.01 * peak);
  assert.ok(first >= 0.5 * SR - sample.onsetFrame && first <= 0.5 * SR + 22, `first sound at ${first}`);
  const expectedDb = sample.peakDbfs + note.gainDb + DEFAULTS.level;
  assert.ok(Math.abs(20 * Math.log10(peak) - expectedDb) < 0.15, `peak ${20 * Math.log10(peak)} vs ${expectedDb}`);
});
