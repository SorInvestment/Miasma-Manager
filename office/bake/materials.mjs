// Paints wood, concrete, stone, plaster, and fabric for the office. All of them repeat without a visible edge.
//   node office/bake/materials.mjs   (about 15 seconds)
import { execFileSync } from 'node:child_process';
import { mkdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { isMainThread } from 'node:worker_threads';
import { PI, abs, blend, clamp, cos, exp, floor, hypot, max, min, mix, paint, random, sin, smooth } from './shapes.mjs';
import { share } from './workers.mjs';

const OUT = new URL('../web/materials/', import.meta.url);

/* ---------- noise that repeats ---------- */

const pick = (i, j, seed) => {
  let h = Math.imul(i, 374761393) ^ Math.imul(j, 668265263) ^ Math.imul(seed, 1274126177);
  h = Math.imul(h ^ (h >>> 13), 1103515245);
  return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
};
const wrap = (i, n) => ((i % n) + n) % n;
/** Soft bumps between -1 and 1. x and y run from 0 to 1, with w by h bumps in that range. */
function bumps(x, y, w, h, seed) {
  x *= w; y *= h;
  const i = floor(x), j = floor(y), f = x - i, g = y - j, u = f * f * (3 - 2 * f), v = g * g * (3 - 2 * g), a = wrap(i, w), b = wrap(i + 1, w), c = wrap(j, h), d = wrap(j + 1, h);
  return mix(mix(pick(a, c, seed), pick(b, c, seed), u), mix(pick(a, d, seed), pick(b, d, seed), u), v) * 2 - 1;
}
function layers(x, y, w, h, seed, n) {
  let sum = 0;
  for (let k = 0, much = 0.5; k < n; k++, much /= 2, w *= 2, h *= 2) sum += bumps(x, y, w, h, seed + k * 31) * much;
  return sum;
}
/** Small stones: how deep inside one this place is, from 0 to 1, and its own random number. */
function stones(x, y, n, share, seed) {
  const i = floor(x * n), j = floor(y * n);
  let best = 0, own = 0;
  for (let b = -1; b < 2; b++) for (let a = -1; a < 2; a++) {
    const c = wrap(i + a, n), d = wrap(j + b, n);
    if (pick(c, d, seed) > share) continue;
    const dx = x * n - (i + a + pick(c, d, seed + 1)), dy = y * n - (j + b + pick(c, d, seed + 2)), turn = pick(c, d, seed + 3) * PI, r = 0.18 + pick(c, d, seed + 4) * 0.4;
    const long = (dx * cos(turn) + dy * sin(turn)) / r, wide = (dy * cos(turn) - dx * sin(turn)) / (r * 0.7), deep = 1 - hypot(long, wide) - bumps(x, y, n * 3, n * 3, seed + 5) * 0.25;
    if (deep > best) { best = deep; own = pick(c, d, seed + 6); }
  }
  return [clamp(best * 4), own];
}

/* ---------- what things are made of. Each returns a color for a place between 0 and 1. ---------- */

/** Boards next to each other, cut from trunks. Growth rings are circles around the heart of each trunk, so a cut shows them as arches and lines. */
function wood({ light, dark, red, seed, pores, ring }) {
  const LONG = 2.4, WIDE = 1.2, BOARDS = 8, board = WIDE / BOARDS, colors = [light, dark, red].map(paint);
  const own = Array.from({ length: BOARDS }, (_, n) => { const r = random(seed * 100 + n); return { heart: (r() - 0.5) * 0.24, deep: 0.03 + r() * 0.08, wave: Array.from({ length: 6 }, () => r() * 2 * PI), tone: (r() - 0.5) * 0.3, warm: r() * 0.35, ring: ring * (0.75 + r() * 0.6), flip: r() < 0.5 ? 1 : -1 }; });
  return (u, v) => {
    const n = min(BOARDS - 1, floor(v * BOARDS)), { heart, deep, wave, tone, warm, ring: space, flip } = own[n], x = u * 2 * PI, y = v * WIDE - (n + 0.5) * board;
    const depth = deep + 0.022 * sin(x + wave[0]) + 0.011 * sin(2 * x + wave[1]) + 0.004 * sin(5 * x + wave[2]), side = y - heart - 0.018 * sin(x + wave[3]) - 0.006 * sin(3 * x + wave[4]);
    const far = hypot(side, max(depth, 0.004)) + 0.0035 * bumps(u, v, 7, 32, seed + n) + 0.0011 * bumps(u, v, 22, 110, seed + 9), q = far / space + 0.9 * bumps(far / space / 40, 0.5, 9, 1, seed + n * 3), year = floor(q), f = q - year;
    const late = smooth(0.25, 0.9, f) * (1 - smooth(0.92, 1, f)) * (0.45 + 0.55 * pick(year, n, seed));
    const streak = bumps(u, v, 18, 380, seed + 1) * 0.5 + bumps(u, v, 40, 1000, seed + 2) * 0.5, cloud = layers(u, v, 3, 14, seed + 3, 3), ripple = bumps(u, v, 90, 9, seed + 4) * bumps(u, v, 5, 6, seed + 5);
    // Pores are short dark lines along the grain, mostly where the wood of spring begins.
    const row = floor(v * 1024), cell = u * 150 + pick(row, 7, seed) * 150, pore = pick(wrap(floor(cell), 150), row, seed + 6) < pores * (1.6 - late * 1.4) ? sin((cell % 1) * PI) : 0;
    const t = clamp(0.34 + tone + late * 0.42 + streak * 0.13 + cloud * 0.3 + ripple * 0.06 * flip + pore * 0.34), seam = smooth(0.0011, 0.0003, board / 2 - abs(y));
    return blend(blend(colors[0], colors[1], t), colors[2], clamp(warm + cloud * 0.4) * 0.6).map((c) => c * (1 - seam * 0.55));
  };
}
/** One slab of polished concrete with the joints around it. */
function concrete(u, v) {
  const cloud = layers(u, v, 3, 3, 1, 6), wipe = bumps(u + 0.05 * bumps(u, v, 2, 2, 5), v, 5, 40, 6) * smooth(-0.2, 0.6, bumps(u, v, 3, 3, 7));
  const [big, a] = stones(u, v, 150, 0.5, 20), [small, b] = stones(u, v, 340, 0.65, 30), line = abs(layers(u + 0.03 * bumps(u, v, 9, 9, 40), v, 2, 2, 41, 5)), crack = smooth(0.003, 0.0006, line) * smooth(0.05, 0.4, bumps(u, v, 3, 3, 42));
  const edge = min(u, v, 1 - u, 1 - v) * 2.5, tone = (1 + cloud * 0.55 + wipe * 0.05 + bumps(u, v, 512, 512, 50) * 0.05) * (1 - crack * 0.35) * (1 - 0.6 * smooth(0.0042, 0.0022, edge));
  let c = blend(paint('#a9a094'), paint('#a39380'), clamp(0.4 + cloud * 1.5));
  for (const [deep, own, much] of [[small, b, 0.45], [big, a, 0.62]]) c = blend(c, STONES[floor(own * STONES.length)], deep * much);
  return c.map((p) => p * tone);
}
const STONES = ['#7d7468', '#c9beae', '#8f7d69', '#b5a998', '#6f675e', '#d8cfc2', '#a08e7a'].map(paint);
/** Pale marble with long, thin veins that all run the same way. */
function stone(u, v) {
  const bend = layers(u, v, 2, 2, 3, 5), vein = (a, b, lines, seed, thin) => { const t = a * u + b * v + bend * 0.55 + 0.12 * layers(u, v, 6, 6, seed, 4), d = abs(t * lines - floor(t * lines) - 0.5) * 2; return smooth(1 - thin, 1, d) ** 2 * smooth(-0.35, 0.55, layers(u, v, 4, 4, seed + 5, 3) * 1.6); };
  const strong = vein(1, 2, 1, 60, 0.09), soft = vein(1, 2, 1, 60, 0.6), fine = vein(2, 3, 2, 80, 0.05), cloud = layers(u, v, 4, 4, 41, 5);
  return blend(blend(paint('#ece7de'), paint('#d8d0c3'), clamp(0.3 + cloud * 0.9)), paint('#7f6f5c'), clamp(strong * 0.6 + soft * 0.16 + fine * 0.3)).map((c) => c * (1 + bumps(u, v, 400, 400, 51) * 0.015));
}
/** Plaster, smoothed by hand. */
function plaster(u, v) {
  const c = cos(0.5), s = sin(0.5), stroke = bumps(u + v, v - u, 7, 34, 2) * 0.5 + bumps(u * 2 - v, v * 2 + u, 5, 30, 3) * 0.5;
  return paint('#e9e0d2').map((p) => p * (1 + layers(u, v, 3, 3, 4, 5) * 0.09 + stroke * 0.022 * (c + s) + bumps(u, v, 256, 256, 5) * 0.022));
}
/** Woven threads, seen from close up. Each one runs over two others, then under two. White, so each piece of fabric can have its own color. */
function weave(u, v) {
  const N = 64, x = (u + (bumps(u, v, 6, 24, 1) * 0.2) / N) * N, y = (v + (bumps(v, u, 6, 24, 2) * 0.2) / N) * N, i = floor(x), j = floor(y), step = wrap(i + j, 4), over = step < 2;
  const [across, along, thread, place] = over ? [x - i, (step + y - j) / 2, i, v] : [y - j, (step - 2 + x - i) / 2, j + N, u], side = across * 2 - 1, round = Math.sqrt(max(0, 1 - side * side * 1.02)), arch = max(0, 1 - ((along * 2 - 1) ** 2) ** 1.6);
  const own = wrap(thread, 2 * N), hairs = sin((along * 2.6 + side * 0.7 + pick(own, 5, 7)) * 2 * PI * 1.5) * 0.5 + bumps(place, across / 8, 900, 24, own) * 0.35, tone = (pick(own, 3, 7) - 0.5) * 0.16 + bumps(place, 0.3, 24, 1, 100 + own) * 0.1;
  return Array(3).fill(clamp(0.16 + 0.62 * round * (0.35 + 0.65 * arch) + round * hairs * 0.13 + tone * round + layers(u, v, 60, 60, 9, 3) * 0.08, 0.05, 0.98) ** 1.2);
}

const PICTURES = {
  walnut: { size: [2048, 1024], quality: 82, color: () => wood({ light: '#8d6643', dark: '#3b2415', red: '#6d4129', seed: 4, pores: 0.12, ring: 0.0052 }) },
  oak: { size: [2048, 1024], quality: 82, color: () => wood({ light: '#c4935f', dark: '#855630', red: '#b57a45', seed: 7, pores: 0.2, ring: 0.0042 }) },
  concrete: { size: [1024, 1024], quality: 88, color: () => concrete },
  stone: { size: [1024, 1024], quality: 88, color: () => stone },
  plaster: { size: [512, 512], quality: 88, color: () => plaster },
  weave: { size: [512, 512], quality: 86, color: () => weave },
};

export default function start({ name, size: [W, H], out }) {
  const color = PICTURES[name].color();
  return (from, to) => {
    for (let j = from; j < to; j++) for (let i = 0; i < W; i++) {
      // Four looks at each dot keep thin lines smooth.
      const sum = [0, 0, 0];
      for (let k = 0; k < 4; k++) { const c = color((i + 0.25 + (k & 1) / 2) / W, (j + 0.25 + (k >> 1) / 2) / H); for (let a = 0; a < 3; a++) sum[a] += c[a] / 4; }
      out.set(sum, (j * W + i) * 3);
    }
  };
}

if (isMainThread && process.argv[1] === fileURLToPath(import.meta.url)) {
  mkdirSync(OUT, { recursive: true });
  const only = process.argv.slice(2), shown = (v) => (v <= 0.0031308 ? v * 12.92 : 1.055 * v ** (1 / 2.4) - 0.055) * 255;
  for (const [name, { size, quality }] of Object.entries(PICTURES).filter(([name]) => !only.length || only.includes(name))) {
    const [W, H] = size, out = new Float32Array(new SharedArrayBuffer(W * H * 12)), r = random(3), mean = [0, 0, 0];
    await share(import.meta.url, { name, size, out }, H);
    out.forEach((v, i) => { mean[i % 3] += v / (W * H); });
    const save = 'import sys; from PIL import Image; w, h, q, name = sys.argv[1:]; Image.frombytes("RGB", (int(w), int(h)), sys.stdin.buffer.read()).save(name, quality=int(q), method=6)';
    execFileSync('python3', ['-I', '-c', save, W, H, quality, fileURLToPath(new URL(`${name}.webp`, OUT))], { input: Buffer.from(Uint8Array.from(out, (v) => clamp(shown(v) + r() - 0.5, 0, 255) + 0.5)) });
    console.log(`${name}: ${W} x ${H}, on average #${mean.map((v) => Math.round(shown(v)).toString(16).padStart(2, '0')).join('')}`);
  }
}
