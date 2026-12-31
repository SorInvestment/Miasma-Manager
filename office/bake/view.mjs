// Computes the light on the view outside once and saves it for the office. Takes a few minutes:
//   node office/bake/view.mjs          (needs Python with Pillow to save the pictures)
//   node office/bake/view.mjs --quick  (a rough version in seconds)
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { isMainThread } from 'node:worker_threads';
import { gzipSync } from 'node:zlib';
import { haze, lighter } from './light.mjs';
import { GLOW, LEAF, ROOF, SOLID, WALL, WATER, floor, hypot, max, min, mix, pow, random, sqrt } from './shapes.mjs';
import { clouds, mountains } from './sky.mjs';
import { buildTree, tracer } from './trace.mjs';
import { EDGE, RIVER, farBank, groundColor, land, nearBank, valley } from './valley.mjs';
import { share, sharedCopy } from './workers.mjs';

const EYE = [0, 1.62, -5], HERE = new URL('.', import.meta.url), OUT = new URL('../web/view/', import.meta.url);

/** Three strips of the ground share one picture: the terrace floor, the river, and the land across it. */
const reach = (d) => 140 + 0.9 * d;
export const STRIPS = {
  floor: { rows: 0.28, at: (u, v) => [u * 40 - 20, -7.9 - v * (-7.9 - EDGE)], find: (x, z) => [(x + 20) / 40, (-7.9 - z) / (-7.9 - EDGE)] },
  river: { rows: 0.25, at: (u, v) => { const x = (u * 2 - 1) * 170; return [x, mix(nearBank(x) + 0.6, farBank(x), v)]; }, find: (x, z) => [x / 340 + 0.5, (nearBank(x) + 0.6 - z) / (nearBank(x) + 0.6 - farBank(x))] },
  land: { rows: 0.47, at: (u, v) => { const d = v * v * 351, x = (u * 2 - 1) * reach(d); return [x, farBank(x) - d]; }, find: (x, z) => { const d = max(0, farBank(x) - z); return [x / reach(d) / 2 + 0.5, sqrt(d / 351)]; } },
};
const BRIGHT = 3; // the brightest light that the pictures can hold

/* ---------- jobs for the cores ---------- */

export default function start(data) {
  return { see, light, ground, clouds, mountains }[data.task](data);
}

/** Look through the glass from everywhere in the office, and note every triangle that shows. */
function see({ scene, seen }) {
  const { trace, hit } = tracer(scene.tree);
  return (from, to) => {
    const r = random(from + 1);
    for (let i = from; i < to; i++) {
      const x = r() * 19.2 - 9.6, y = r() < 0.6 ? 1.62 : 0.35 + r() * 2.95, z = -7.6 + r() ** 1.6 * 19.2, wx = r() * 20 - 10, wy = 0.08 + r() * 4.8;
      if (wx > -1.7 && wx < 3.6) continue; // the walnut wall
      const dx = wx - x, dy = wy - y, dz = -8 - z, l = hypot(dx, dy, dz);
      if (trace(wx, wy, -8, dx / l, dy / l, dz / l, 5000)) seen[hit.triangle] = 1;
    }
  };
}

function light({ scene, points, samples, out }) {
  return (from, to) => {
    const { gather } = lighter(scene, random(from + 5)), sum = [0, 0, 0], one = [0, 0, 0];
    for (let i = from; i < to; i++) {
      const p = points[i] * 3, [x, y, z] = scene.at.subarray(p, p + 3), n = scene.facing.subarray(p, p + 3), type = scene.kind[points[i]];
      sum.fill(type === GLOW ? 1 : 0);
      if (type !== GLOW) for (let s = 0; s < samples; s++) { gather(x, y, z, n, type, 2, one); for (let k = 0; k < 3; k++) sum[k] += min(one[k], 8) / samples; }
      for (let k = 0; k < 3; k++) sum[k] *= scene.color[p + k];
      const dx = x - EYE[0], dy = y - EYE[1], dz = z - EYE[2], l = hypot(dx, dy, dz);
      out.set(haze(sum, max(0, l - 6), dx / l, dy / l, dz / l), i * 3);
    }
  };
}

function ground({ scene, strip, W, H, samples, landParts, out }) {
  const { at } = STRIPS[strip];
  return (from, to) => {
    const r = random(from + 9), { trace, hit, look, gather } = lighter(scene, r), sum = [0, 0, 0], one = [0, 0, 0], up = [0, 1, 0];
    for (let j = from; j < to; j++) for (let i = 0; i < W; i++) {
      const [x, z] = at((i + 0.5) / W, (j + 0.5) / H);
      sum.fill(0);
      let y = 0;
      if (strip === 'river') {
        const dx = x - EYE[0], dy = RIVER - EYE[1], dz = z - EYE[2], l = hypot(dx, dy, dz);
        for (let s = 0; s < samples; s++) {
          // Mirror the world in water that is only a little rough
          const tx = (r() - 0.5) * 0.02, rx = dx / l + tx, ry = -dy / l + (s / samples - 0.5) * 0.05, rz = dz / l;
          look(x, RIVER + 0.02, z, rx, max(0.004, ry), rz, 1, one);
          for (let k = 0; k < 3; k++) sum[k] += min(one[k], 3) / samples;
        }
        const mirror = 0.03 + 0.97 * pow(1 - min(1, -dy / l), 5), deep = [0.03, 0.05, 0.042];
        for (let k = 0; k < 3; k++) sum[k] = mix(deep[k], sum[k], min(1, mirror * 1.25));
        haze(sum, l, dx / l, dy / l, dz / l);
      } else {
        const n = [0, 1, 0];
        if (strip === 'land') {
          // Start from the drawn surface, which is a little simpler than the real shape of the land.
          y = land(x, z);
          for (let top = y + 2.5, k = 0; k < 5 && trace(x, top, z, 0, -1, 0, 6); k++) { const t = hit.triangle; top -= hit.t + 0.001; if (t >= landParts[0] && t < landParts[1]) { y = top + 0.001; break; } }
          const e = 0.8, nx = land(x - e, z) - land(x + e, z), nz = land(x, z - e) - land(x, z + e), l = hypot(nx, 2 * e, nz);
          n[0] = nx / l; n[1] = (2 * e) / l; n[2] = nz / l;
        }
        for (let s = 0; s < samples; s++) { gather(x, y + 0.015, z, n, SOLID, 2, one); for (let k = 0; k < 3; k++) sum[k] += min(one[k], 8) / samples; }
        if (strip === 'land') {
          const c = groundColor(x, z), dx = x - EYE[0], dy = y - EYE[1], dz = z - EYE[2], l = hypot(dx, dy, dz);
          for (let k = 0; k < 3; k++) sum[k] *= c[k];
          haze(sum, l, dx / l, dy / l, dz / l);
        }
      }
      out.set(sum, (j * W + i) * 3);
    }
  };
}

/* ---------- saving ---------- */

const curve = (c) => (c <= 0.0031308 ? c * 12.92 : 1.055 * c ** (1 / 2.4) - 0.055);
function savePicture(name, W, H, light, bright, quality) {
  const rgb = Buffer.alloc(W * H * 3), r = random(3);
  for (let i = 0; i < rgb.length; i++) rgb[i] = min(255, max(0, curve(min(1, max(0, light[i] / bright))) * 255 + r()));
  const save = 'import sys; from PIL import Image; w, h, q, name = sys.argv[1:]; Image.frombytes("RGB", (int(w), int(h)), sys.stdin.buffer.read()).save(name, quality=int(q), method=6)';
  execFileSync('python3', ['-I', '-c', save, W, H, quality, fileURLToPath(new URL(name, OUT))], { input: rgb });
}

/** Groups of triangles that the office draws together. Positions and colors are packed into 12 bytes per point. */
function pack(scene, groups, lights, slot) {
  const heads = [], blobs = [];
  for (const { name, triangles, uv } of groups) {
    const renamed = new Map(), points = [], index = new Uint32Array(triangles.length * 3);
    triangles.forEach((t, i) => { for (let k = 0; k < 3; k++) { const p = scene.index[t * 3 + k]; if (!renamed.has(p)) renamed.set(p, points.push(p) - 1); index[i * 3 + k] = renamed.get(p); } });
    const lo = [0, 1, 2].map((k) => points.reduce((m, p) => min(m, scene.at[p * 3 + k]), Infinity)), hi = [0, 1, 2].map((k) => points.reduce((m, p) => max(m, scene.at[p * 3 + k]), -Infinity)), size = hi.map((v, k) => max(v - lo[k], 0.001));
    const at = new Uint16Array(points.length * 4), color = new Uint8Array(points.length * 4), flat = uv && new Uint16Array(points.length * 2);
    points.forEach((p, i) => {
      for (let k = 0; k < 3; k++) at[i * 4 + k] = Math.round(((scene.at[p * 3 + k] - lo[k]) / size[k]) * 65535);
      if (uv) { const [u, v] = uv(scene.at[p * 3], scene.at[p * 3 + 2]); flat[i * 2] = min(1, max(0, u)) * 65535; flat[i * 2 + 1] = min(1, max(0, v)) * 65535; return; }
      // Color: red, green, and blue as shares of the brightest one, and how bright that is
      const l = lights.subarray(slot.get(p) * 3, slot.get(p) * 3 + 3), top = min(4, max(l[0], l[1], l[2], 0.001)), much = max(1, Math.ceil(sqrt(top / 4) * 255)), whole = (much / 255) ** 2 * 4;
      for (let k = 0; k < 3; k++) color[i * 4 + k] = min(255, Math.round((l[k] / whole) * 255));
      color[i * 4 + 3] = much;
    });
    // Differences between neighbors compress better than the numbers themselves.
    const steps = (list, width) => { const out = list.slice(); for (let i = list.length - 1; i >= width; i--) out[i] = list[i] - list[i - width]; return Buffer.from(out.buffer); };
    heads.push({ name, points: points.length, triangles: triangles.length, lo, size, flat: Boolean(uv) });
    blobs.push(steps(at, 4), uv ? steps(flat, 2) : steps(color, 4), steps(index, 1));
  }
  return { heads, blobs };
}

/** Changes when any file that shapes the view changes. */
export function recipe() {
  const hash = createHash('sha256');
  for (const file of ['light.mjs', 'shapes.mjs', 'sky.mjs', 'trace.mjs', 'valley.mjs', 'view.mjs']) hash.update(readFileSync(new URL(file, HERE), 'utf8').replaceAll('\r\n', '\n'));
  return hash.digest('hex').slice(0, 16);
}

if (isMainThread && process.argv[1] === fileURLToPath(import.meta.url)) {
  const quick = process.argv.includes('--quick'), began = performance.now(), say = (text) => console.log(`${((performance.now() - began) / 1000).toFixed(1)} s: ${text}`);
  const v = valley(), index = sharedCopy(Uint32Array, v.index), at = sharedCopy(Float32Array, v.at);
  const scene = { at, facing: sharedCopy(Float32Array, v.facing), color: sharedCopy(Float32Array, v.color), kind: sharedCopy(Uint8Array, v.kind), index, tree: buildTree(at, index) };
  const count = index.length / 3, seen = sharedCopy(Uint8Array, new Uint8Array(count)), floats = (n) => new Float32Array(new SharedArrayBuffer(n * 4));
  say(`${v.count} points, ${count} triangles`);
  await share(import.meta.url, { task: 'see', scene, seen }, quick ? 4e6 : 4e7);
  // Keep the neighbors of every triangle that shows, so no holes appear.
  const near = new Uint8Array(v.count);
  for (let t = 0; t < count; t++) if (seen[t]) for (let k = 0; k < 3; k++) near[index[t * 3 + k]] = 1;
  const groups = new Map();
  v.parts.forEach(({ name, from }, i) => {
    for (let t = from; t < (v.parts[i + 1]?.from ?? count); t++) {
      if (![0, 1, 2].some((k) => near[index[t * 3 + k]])) continue;
      const type = v.kind[index[t * 3]], uv = STRIPS[name]?.find, group = uv ? name : `${name === 'terrace' ? 'near' : 'far'} ${{ [LEAF]: 'leaf', [ROOF]: 'roof', [WALL]: 'wall' }[type] ?? 'plain'}`;
      if (!groups.has(group)) groups.set(group, { name: group, triangles: [], uv });
      groups.get(group).triangles.push(t);
    }
  });
  const slot = new Map(), points = [];
  for (const { triangles, uv } of groups.values()) if (!uv) for (const t of triangles) for (let k = 0; k < 3; k++) { const p = index[t * 3 + k]; if (!slot.has(p)) slot.set(p, points.push(p) - 1); }
  say(`${points.length} points show`);
  const lights = floats(points.length * 3);
  await share(import.meta.url, { task: 'light', scene, points: sharedCopy(Uint32Array, points), samples: quick ? 12 : 160, out: lights }, points.length);
  say('light on the shapes');
  const W = quick ? 1024 : 2048, H = W / 2, landAt = v.parts.findIndex(({ name }) => name === 'land'), landParts = [v.parts[landAt].from, v.parts[landAt + 1].from], picture = new Float32Array(W * H * 3);
  let row = 0;
  for (const [strip, { rows }] of Object.entries(STRIPS)) {
    const high = floor(rows * H), out = floats(W * high * 3), samples = quick ? 6 : { floor: 160, river: 40, land: 64 }[strip];
    await share(import.meta.url, { task: 'ground', scene, strip, W, H: high, samples, landParts, out }, high);
    picture.set(out, row * W * 3);
    row += high;
    say(`light on the ${strip}`);
  }
  savePicture('ground.webp', W, H, picture, BRIGHT, 90);
  const DW = quick ? 2048 : 4096, DH = DW / 4, high = floats(DW * DH * 3);
  await share(import.meta.url, { task: 'clouds', W: DW, H: DH, out: high }, DH / 4);
  say('the clouds');
  await share(import.meta.url, { task: 'mountains', W: DW, H: DH, fine: quick ? 1 : 2, out: high }, DW);
  savePicture('sky.webp', DW, DH, high, BRIGHT, 88);
  say('the sky');
  const { heads, blobs } = pack(scene, groups.values(), lights, slot), head = Buffer.from(JSON.stringify({ recipe: recipe(), quick, bright: BRIGHT, strips: Object.fromEntries(Object.entries(STRIPS).map(([name, { rows }]) => [name, floor(rows * H) / H])), groups: heads }));
  const size = Buffer.alloc(4);
  size.writeUInt32LE(head.length);
  writeFileSync(new URL('shapes.bin.gz', OUT), gzipSync(Buffer.concat([size, head, Buffer.alloc((4 - (head.length % 4)) % 4), ...blobs]), { level: 9 }));
  for (const { name, points: p, triangles } of heads) console.log(`  ${name}: ${p} points, ${triangles} triangles`);
  say('saved');
}
