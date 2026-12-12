/**
 * Velocity layers from recorded dynamics, and round-robin choice inside a layer.
 *
 * The usable strokes of an articulation are sorted by measured loudness and split into contiguous layers with the
 * optimal one-dimensional partition (least squared deviation from each layer's mean, Fisher/Jenks natural breaks).
 * Every layer holds at least LAYERS.minPerLayer strokes (so it has a round-robin alternative); the layer count is the
 * smallest that keeps every layer within LAYERS.maxSpanDb, or the tightest possible; a large articulation gets at
 * least ceil(n / (2 x round-robin cap)) layers so its recorded variety is used rather than discarded. No layer is invented: a layer exists only where strokes were played.
 */

export const LAYERS = { maxLayers: 4, maxSpanDb: 9, minPerLayer: 2, roundRobinCap: 5 } as const;

/**
 * Optimal contiguous partition of sorted values into k groups of at least `minSize` values; returns the start index of
 * each group.
 */
export function naturalBreaks(sorted: readonly number[], k: number, minSize = 1): number[] {
  const n = sorted.length;
  if (k < 1 || k * minSize > n) throw new RangeError(`cannot split ${n} values into ${k} groups of ${minSize}`);
  const prefix = [0], prefix2 = [0];
  for (const v of sorted) { prefix.push(prefix[prefix.length - 1]! + v); prefix2.push(prefix2[prefix2.length - 1]! + v * v); }
  const cost = (i: number, j: number) => { // squared deviation of sorted[i..j)
    const m = j - i, s = prefix[j]! - prefix[i]!;
    return prefix2[j]! - prefix2[i]! - (s * s) / m;
  };
  // best[g][j]: minimal cost of splitting the first j values into g groups; from[g][j]: start of the last group
  const best: number[][] = [], from: number[][] = [];
  for (let g = 0; g <= k; g++) { best.push(new Array(n + 1).fill(Infinity)); from.push(new Array(n + 1).fill(0)); }
  best[0]![0] = 0;
  for (let g = 1; g <= k; g++) {
    for (let j = g * minSize; j <= n; j++) {
      for (let i = (g - 1) * minSize; i <= j - minSize; i++) {
        if (best[g - 1]![i] === Infinity) continue;
        const c = best[g - 1]![i]! + cost(i, j);
        if (c < best[g]![j]! - 1e-12) { best[g]![j] = c; from[g]![j] = i; }
      }
    }
  }
  const starts: number[] = [];
  let j = n;
  for (let g = k; g >= 1; g--) { const i = from[g]![j]!; starts.unshift(i); j = i; }
  return starts;
}

export interface LayerChoice { k: number; starts: number[]; spans: number[]; sizes: number[]; rule: string }

/** Choose the layer count for sorted loudness values (dB). */
export function chooseLayers(sorted: readonly number[], o = LAYERS): LayerChoice {
  const n = sorted.length;
  const describe = (k: number) => {
    const starts = naturalBreaks(sorted, k, n >= o.minPerLayer ? o.minPerLayer : 1);
    const ends = [...starts.slice(1), n];
    return { k, starts, spans: starts.map((s, g) => sorted[ends[g]! - 1]! - sorted[s]!), sizes: starts.map((s, g) => ends[g]! - s) };
  };
  if (n <= 1) return { ...describe(Math.max(1, n)), rule: 'single stroke' };
  const kMin = Math.min(o.maxLayers, Math.max(1, Math.ceil(n / (2 * o.roundRobinCap))));
  const kMax = Math.min(o.maxLayers, Math.floor(n / o.minPerLayer));
  const options = [];
  for (let k = Math.min(kMin, kMax); k <= kMax; k++) options.push(describe(k));
  const fit = options.find(c => Math.max(...c.spans) <= o.maxSpanDb);
  if (fit) return { ...fit, rule: `smallest layer count from ${Math.min(kMin, kMax)} with spans <= ${o.maxSpanDb} dB` };
  const tightest = options.reduce((a, b) => (Math.max(...b.spans) < Math.max(...a.spans) - 1e-9 ? b : a));
  return { ...tightest, rule: `no count keeps spans <= ${o.maxSpanDb} dB; tightest of ${options.map(c => c.k).join('/')}` };
}

/**
 * Deterministic round-robin: a small seeded generator (mulberry32) picks among the alternatives, never repeating the
 * sample played last in the same layer when there is more than one. Integer arithmetic only.
 */
export function mulberry32(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** String -> 32-bit seed (FNV-1a). */
export function hashSeed(text: string): number {
  let h = 0x811c9dc5;
  for (let i = 0; i < text.length; i++) { h ^= text.charCodeAt(i); h = Math.imul(h, 0x01000193) >>> 0; }
  return h >>> 0;
}
