/**
 * Small DSP toolkit for analysing the MEINL recordings: radix-2 FFT, Hann windows, ITU-R BS.1770 K-weighting,
 * band energies and envelopes. Pure functions on Float64Array; no I/O and no randomness.
 */

const twiddleCache = new Map<number, { cos: Float64Array; sin: Float64Array; rev: Uint32Array }>();
function plan(n: number) {
  let p = twiddleCache.get(n);
  if (p) return p;
  if (n < 2 || (n & (n - 1)) !== 0) throw new Error(`FFT size must be a power of two, got ${n}`);
  const cos = new Float64Array(n / 2), sin = new Float64Array(n / 2), rev = new Uint32Array(n);
  for (let i = 0; i < n / 2; i++) { cos[i] = Math.cos((2 * Math.PI * i) / n); sin[i] = -Math.sin((2 * Math.PI * i) / n); }
  const bits = Math.log2(n);
  for (let i = 0; i < n; i++) { let r = 0; for (let b = 0; b < bits; b++) r |= ((i >> b) & 1) << (bits - 1 - b); rev[i] = r; }
  p = { cos, sin, rev };
  twiddleCache.set(n, p);
  return p;
}

/** In-place iterative complex FFT (forward). */
export function fft(re: Float64Array, im: Float64Array): void {
  const n = re.length, { cos, sin, rev } = plan(n);
  for (let i = 0; i < n; i++) { const j = rev[i]!; if (j > i) { let t = re[i]!; re[i] = re[j]!; re[j] = t; t = im[i]!; im[i] = im[j]!; im[j] = t; } }
  for (let size = 2; size <= n; size *= 2) {
    const half = size / 2, step = n / size;
    for (let start = 0; start < n; start += size) {
      for (let k = 0; k < half; k++) {
        const wr = cos[k * step]!, wi = sin[k * step]!, a = start + k, b = a + half;
        const tr = re[b]! * wr - im[b]! * wi, ti = re[b]! * wi + im[b]! * wr;
        re[b] = re[a]! - tr; im[b] = im[a]! - ti; re[a] = re[a]! + tr; im[a] = im[a]! + ti;
      }
    }
  }
}

const hannCache = new Map<number, Float64Array>();
export function hann(n: number): Float64Array {
  let w = hannCache.get(n);
  if (!w) { w = new Float64Array(n); for (let i = 0; i < n; i++) w[i] = 0.5 - 0.5 * Math.cos((2 * Math.PI * i) / n); hannCache.set(n, w); }
  return w;
}

/**
 * Power spectrum |X[k]|^2, k = 0..fftSize/2, of `x[start .. start+win)` (zero outside the signal), Hann-windowed and
 * zero-padded to fftSize.
 */
export function powerSpectrum(x: Float64Array, start: number, win: number, fftSize = win): Float64Array {
  const re = new Float64Array(fftSize), im = new Float64Array(fftSize), w = hann(win);
  for (let i = 0; i < win; i++) { const j = start + i; re[i] = j >= 0 && j < x.length ? x[j]! * w[i]! : 0; }
  fft(re, im);
  const out = new Float64Array(fftSize / 2 + 1);
  for (let k = 0; k <= fftSize / 2; k++) out[k] = re[k]! * re[k]! + im[k]! * im[k]!;
  return out;
}

export const db = (power: number) => 10 * Math.log10(power + 1e-20);
export const ampDb = (amp: number) => 20 * Math.log10(Math.abs(amp) + 1e-12);

/** Sum of power-spectrum bins whose centre frequency lies in [lo, hi). */
export function bandPower(spec: Float64Array, sampleRate: number, fftSize: number, lo: number, hi: number): number {
  const a = Math.max(0, Math.ceil((lo * fftSize) / sampleRate)), b = Math.min(spec.length, Math.ceil((hi * fftSize) / sampleRate));
  let s = 0;
  for (let k = a; k < b; k++) s += spec[k]!;
  return s;
}

/** Power-weighted mean frequency of bins in [lo, hi). */
export function centroid(spec: Float64Array, sampleRate: number, fftSize: number, lo = 20, hi = 20000): number {
  const a = Math.max(1, Math.ceil((lo * fftSize) / sampleRate)), b = Math.min(spec.length, Math.ceil((hi * fftSize) / sampleRate));
  let s = 0, w = 0;
  for (let k = a; k < b; k++) { s += spec[k]!; w += spec[k]! * ((k * sampleRate) / fftSize); }
  return s > 0 ? w / s : 0;
}

/** Frequency of the strongest bin in [lo, hi), refined by parabolic interpolation on log power. */
export function peakFrequency(spec: Float64Array, sampleRate: number, fftSize: number, lo: number, hi: number): { hz: number; power: number } {
  const a = Math.max(1, Math.ceil((lo * fftSize) / sampleRate)), b = Math.min(spec.length - 1, Math.ceil((hi * fftSize) / sampleRate));
  let best = a;
  for (let k = a; k < b; k++) if (spec[k]! > spec[best]!) best = k;
  const l = db(spec[best - 1]!), c = db(spec[best]!), r = db(spec[best + 1]!);
  const den = l - 2 * c + r, delta = den !== 0 ? Math.max(-0.5, Math.min(0.5, (0.5 * (l - r)) / den)) : 0;
  return { hz: ((best + delta) * sampleRate) / fftSize, power: spec[best]! };
}

/** Biquad section (direct form I). */
export interface Biquad { b0: number; b1: number; b2: number; a1: number; a2: number }
export function filter(x: Float64Array, sections: Biquad[]): Float64Array {
  let y: Float64Array = x;
  for (const s of sections) {
    const out = new Float64Array(y.length);
    let x1 = 0, x2 = 0, y1 = 0, y2 = 0;
    for (let i = 0; i < y.length; i++) {
      const xi = y[i]!, yi = s.b0 * xi + s.b1 * x1 + s.b2 * x2 - s.a1 * y1 - s.a2 * y2;
      out[i] = yi; x2 = x1; x1 = xi; y2 = y1; y1 = yi;
    }
    y = out;
  }
  return y;
}

/** ITU-R BS.1770 K-weighting (pre-filter shelf + RLB high-pass) at any sample rate (libebur128 formulation). */
export function kWeighting(sampleRate: number): Biquad[] {
  let f0 = 1681.974450955533, G = 3.999843853973347, Q = 0.7071752369554196;
  let K = Math.tan((Math.PI * f0) / sampleRate);
  const Vh = Math.pow(10, G / 20), Vb = Math.pow(Vh, 0.4996667741545416);
  let a0 = 1 + K / Q + K * K;
  const shelf: Biquad = { b0: (Vh + (Vb * K) / Q + K * K) / a0, b1: (2 * (K * K - Vh)) / a0, b2: (Vh - (Vb * K) / Q + K * K) / a0, a1: (2 * (K * K - 1)) / a0, a2: (1 - K / Q + K * K) / a0 };
  f0 = 38.13547087602444; Q = 0.5003270373238773;
  K = Math.tan((Math.PI * f0) / sampleRate);
  a0 = 1 + K / Q + K * K;
  const highpass: Biquad = { b0: 1, b1: -2, b2: 1, a1: (2 * (K * K - 1)) / a0, a2: (1 - K / Q + K * K) / a0 };
  return [shelf, highpass];
}

/** Mean square of x[a .. b). */
export function meanSquare(x: Float64Array, a: number, b: number): number {
  const s = Math.max(0, a), e = Math.min(x.length, b);
  if (e <= s) return 0;
  let acc = 0;
  for (let i = s; i < e; i++) acc += x[i]! * x[i]!;
  return acc / (e - s);
}

/** RMS envelope in dB on a fixed frame grid: value k covers x[k*hop .. k*hop+win). */
export function rmsEnvelopeDb(x: Float64Array, hop: number, win: number, from = 0, to = x.length): Float64Array {
  const n = Math.max(0, Math.floor((to - from - win) / hop) + 1);
  const out = new Float64Array(n);
  for (let k = 0; k < n; k++) out[k] = db(meanSquare(x, from + k * hop, from + k * hop + win));
  return out;
}

export function percentile(values: ArrayLike<number>, p: number): number {
  const a = Array.from(values).sort((x, y) => x - y);
  if (!a.length) return NaN;
  const pos = (a.length - 1) * p, lo = Math.floor(pos), hi = Math.ceil(pos);
  return a[lo]! + (a[hi]! - a[lo]!) * (pos - lo);
}
export const median = (v: ArrayLike<number>) => percentile(v, 0.5);
