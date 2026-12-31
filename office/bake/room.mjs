// Computes the soft light inside the office once and saves it. Run it after every change to the furniture:
//   node office/bake/room.mjs          (a few minutes)
//   node office/bake/room.mjs --quick  (a rough version in seconds)
import { createHash } from 'node:crypto';
import { readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { isMainThread } from 'node:worker_threads';
import { gzipSync } from 'node:zlib';
import { SUN, lighter } from './light.mjs';
import { PI, abs, clamp, cos, floor, hypot, max, min, random, sin, sqrt } from './shapes.mjs';
import { buildTree, tracer } from './trace.mjs';
import { share, sharedCopy } from './workers.mjs';

const HERE = new URL('.', import.meta.url), OUT = new URL('../web/light/room.bin.gz', import.meta.url);
const WINDOW = 5.5; // the view is drawn darker than it would be, so that it is not all white. The room gets the real light.
const BOUNCE = 1.1; // the same for sunlight that bounces off the floor
const CEILING = [0.5, 0.46, 0.4]; // hidden lights brighten the ceiling, so the back of the room is not dark
const WIDE = 1024;
const AIR = { from: [-9.5, 0.3, -7.5], step: [1, 1.1, 1], size: [20, 5, 20] };
const LAMP = { radius: 0.15, power: 22 };

/* ---------- jobs for the cores ---------- */

export default function start(data) {
  return { visible, view, gather, soften, reach }[data.task](data);
}

/** Look around from everywhere a player can stand, also into the mirroring floor, and note each side that shows. */
function visible({ room, seen }) {
  const { trace, hit } = tracer(room.tree);
  return (from, to) => {
    const r = random(from + 1);
    for (let i = from; i < to; i++) {
      let x = r() * 19.1 - 9.55, y = 0.35 + r() * 2.95, z = r() * 19 - 7.5;
      const up = r() * 2 - 1, turn = r() * 2 * PI, s = sqrt(1 - up * up), dx = cos(turn) * s, dz = sin(turn) * s;
      let dy = up;
      for (let n = 0; n < 2 && trace(x, y, z, dx, dy, dz, 60); n++) {
        const side = room.sideOf[hit.triangle];
        if (side >= 0) seen[side] = 1;
        if (side !== room.floor) break;
        x += dx * hit.t; y = 0.002; z += dz * hit.t; dy = -dy;
      }
    }
  };
}

/** The light that comes from outside, for every direction. */
function view({ scene, size, out }) {
  return (from, to) => {
    const r = random(from + 3), { look } = lighter(scene, r), one = [0, 0, 0];
    for (let i = from; i < to; i++) for (let s = 0; s < 48; s++) {
      const turn = (((i % size) + r()) / size - 0.5) * PI, up = ((floor(i / size) + r()) / size - 0.4) * 1.25 * PI * 0.5 * 1.3, c = cos(up);
      look(0, 1.7, -8.4, sin(turn) * c, sin(up), -cos(turn) * c, 2, one);
      for (let k = 0; k < 3; k++) out[i * 3 + k] += min(one[k], 3) / 48;
    }
  };
}
const upIndex = (y, size) => clamp(floor((Math.asin(y) / (1.25 * PI * 0.5 * 1.3) + 0.4) * size), 0, size - 1);

/** Light that arrives at each spot, on average over all directions. Spots: 8 numbers each, position, direction, and kind. */
function gather({ room, terrace, spots, before, after, near, bad, samples, view: outside, viewSize, lamps, sun, air }) {
  const { trace, hit } = tracer(room.tree), { trace: blocked } = tracer(terrace), { index, facing, color, glow, slot, dot, kind } = room, one = [0, 0, 0], l = [0, 0, 0];
  /** What comes back along a ray. Returns how far it went. */
  function look(x, y, z, dx, dy, dz) {
    if (!trace(x, y, z, dx, dy, dz, 60)) {
      const way = (-8 - z) / dz, high = y + dy * way;
      // Only the glass lets light in. A ray that leaves anywhere else started inside a wall or below the floor.
      if (way < 0 || high < 0 || high > 5) { one.fill(0); return -60; }
      const i = (upIndex(dy, viewSize) * viewSize + clamp(floor((Math.atan2(dx, -dz) / PI + 0.5) * viewSize), 0, viewSize - 1)) * 3;
      for (let k = 0; k < 3; k++) one[k] = outside[i + k] * WINDOW;
      return 60;
    }
    const { t, triangle, u, v } = hit, a = index[triangle * 3], b = index[triangle * 3 + 1], c = index[triangle * 3 + 2], w = 1 - u - v;
    const mix = (list, k) => list[a * 3 + k] * w + list[b * 3 + k] * u + list[c * 3 + k] * v;
    let nx = mix(facing, 0), ny = mix(facing, 1), nz = mix(facing, 2), back = nx * dx + ny * dy + nz * dz > 0;
    if (back && kind[a] === 1) { nx = -nx; ny = -ny; nz = -nz; back = false; }
    if (back) { one.fill(0); return -t; }
    const px = x + dx * t + nx * 0.004, py = y + dy * t + ny * 0.004, pz = z + dz * t + nz * 0.004, cosine = nx * SUN[0] + ny * SUN[1] + nz * SUN[2];
    const shines = cosine > 0 && !trace(px, py, pz, ...SUN, 60, true) && !blocked(px, py, pz, ...SUN, 60, true) ? cosine * BOUNCE : 0;
    // The light that was already there: from the picture of flat sides, or between the corners of round shapes
    const flat = slot[a] < 0, spot = flat ? (Math.round(dot[a * 2 + 1] * w + dot[b * 2 + 1] * u + dot[c * 2 + 1] * v) * WIDE + Math.round(dot[a * 2] * w + dot[b * 2] * u + dot[c * 2] * v)) * 3 : 0;
    for (let k = 0; k < 3; k++) one[k] = glow[a * 3 + k] + mix(color, k) * (sun[k] * shines + (flat ? before[spot + k] : before[slot[a] * 3 + k] * w + before[slot[b] * 3 + k] * u + before[slot[c] * 3 + k] * v));
    return t;
  }
  return (from, to) => {
    const r = random(from * 7 + samples);
    for (let i = from; i < to; i++) {
      const s = i * 8, [x, y, z, nx, ny, nz, type, place] = spots.subarray(s, s + 8), shift = r(), turn = r();
      if (!nx && !ny && !nz) { bad[place] = 1; continue; } // the tip of a leaf
      l.fill(0);
      let backs = 0, closeness = 0;
      const e = abs(nx) > 0.7 ? [0, 1, 0] : [1, 0, 0], ax = ny * e[2] - nz * e[1], ay = nz * e[0] - nx * e[2], az = nx * e[1] - ny * e[0], al = hypot(ax, ay, az), tx = ax / al, ty = ay / al, tz = az / al, bx = ny * tz - nz * ty, by = nz * tx - nx * tz, bz = nx * ty - ny * tx;
      const lean = type === 3 ? new Float64Array(9) : null;
      for (let n = 0; n < samples; n++) {
        const a = ((n + 0.5) / samples + shift) % 1, b = ((n * 0.6180339887 + turn) % 1) * 2 * PI;
        // Kinds: 0 a surface, 1 a leaf that takes light from both sides, 3 a point in the air
        const flip = type === 1 && n % 2 ? -1 : 1, up = type === 3 ? 1 - 2 * a : sqrt(1 - a) * flip, out = type === 3 ? sqrt(max(0, 1 - up * up)) : sqrt(a), c = cos(b) * out, d = sin(b) * out;
        const dx = tx * c + bx * d + nx * up, dy = ty * c + by * d + ny * up, dz = tz * c + bz * d + nz * up, far = look(x + (type === 1 ? nx * 0.004 * flip : 0), y + (type === 1 ? ny * 0.004 * flip : 0), z + (type === 1 ? nz * 0.004 * flip : 0), dx, dy, dz);
        if (far < 0) backs++;
        closeness += 1 / max(abs(far), 0.01);
        for (let k = 0; k < 3; k++) { l[k] += one[k]; if (lean) { lean[k * 3] += one[k] * dx; lean[k * 3 + 1] += one[k] * dy; lean[k * 3 + 2] += one[k] * dz; } }
      }
      if (lean) {
        for (let k = 0; k < 3; k++) { air[place * 12 + k * 4] = l[k] / samples; for (let a = 0; a < 3; a++) air[place * 12 + k * 4 + 1 + a] = (lean[k * 3 + a] / samples) * 3; }
        bad[i] = backs / samples > 0.2 ? 1 : 0;
        continue;
      }
      // The lamps are small, so aim at them
      for (const [cx, cy, cz] of lamps) {
        const gx = cx - x, gy = cy - y, gz = cz - z, far = hypot(gx, gy, gz), cosine = (nx * gx + ny * gy + nz * gz) / far, facing = type === 1 ? abs(cosine) * 0.5 : cosine;
        const bright = facing * LAMP.power * (LAMP.radius / max(far, 0.3)) ** 2;
        if (bright < 0.003) continue;
        let free = 0;
        for (let n = 0; n < 4; n++) {
          const ox = gx + (r() - 0.5) * 0.24, oy = gy + (r() - 0.5) * 0.24, oz = gz + (r() - 0.5) * 0.24, long = hypot(ox, oy, oz);
          if (!trace(x, y, z, ox / long, oy / long, oz / long, long - 0.2, true)) free += 0.25;
        }
        const much = samples * free * bright;
        l[0] += much; l[1] += much * 0.694; l[2] += much * 0.366;
      }
      for (let k = 0; k < 3; k++) after[place * 3 + k] = l[k] / samples;
      near[place] = samples / closeness;
      bad[place] = backs / samples > 0.3 ? 1 : 0;
    }
  };
}

/** Smooth away the grain of each side, but keep shadows sharp where something is close. */
function soften({ rects, before, after, near, bad }) {
  return (from, to) => {
    for (let n = from; n < to; n++) {
      const [x0, y0, w, h, size] = rects.subarray(n * 5, n * 5 + 5);
      for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) {
        const at = (y0 + j) * WIDE + x0 + i, wide = bad[at] ? 0.6 : clamp((near[at] * 0.13) / size, 0.45, 3.5), reach = Math.ceil(wide * 2), sum = [0, 0, 0];
        let all = 0;
        for (let b = max(0, j - reach); b <= min(h - 1, j + reach); b++) for (let a = max(0, i - reach); a <= min(w - 1, i + reach); a++) {
          const p = (y0 + b) * WIDE + x0 + a;
          if (bad[p]) continue;
          const much = Math.exp(-((a - i) ** 2 + (b - j) ** 2) / (2 * wide * wide));
          all += much;
          for (let k = 0; k < 3; k++) sum[k] += before[p * 3 + k] * much;
        }
        for (let k = 0; k < 3; k++) after[at * 3 + k] = all ? sum[k] / all : -1;
      }
      // Spots inside other furniture take the light of their neighbors.
      for (let again = 1; again;) {
        again = 0;
        const fill = [];
        for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) {
          const at = (y0 + j) * WIDE + x0 + i;
          if (after[at * 3] >= 0) continue;
          const sum = [0, 0, 0];
          let all = 0;
          for (let b = max(0, j - 1); b <= min(h - 1, j + 1); b++) for (let a = max(0, i - 1); a <= min(w - 1, i + 1); a++) { const p = ((y0 + b) * WIDE + x0 + a) * 3; if (after[p] >= 0) { all++; for (let k = 0; k < 3; k++) sum[k] += after[p + k]; } }
          if (all) fill.push([at * 3, sum.map((v) => v / all)]);
        }
        for (const [p, v] of fill) { after.set(v, p); again = 1; }
      }
      for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) { const p = ((y0 + j) * WIDE + x0 + i) * 3; if (after[p] < 0) after.fill(0.04, p, p + 3); }
    }
  };
}

/** Where on the flat sides the sun can shine at all. */
function reach({ room, terrace, rects, frames, sunny }) {
  const { trace } = tracer(room.tree), { trace: blocked } = tracer(terrace);
  return (from, to) => {
    for (let n = from; n < to; n++) {
      const [x0, y0, w, h] = rects.subarray(n * 5, n * 5 + 5), f = frames.subarray(n * 12, n * 12 + 12);
      if (f[9] * SUN[0] + f[10] * SUN[1] + f[11] * SUN[2] <= 0) continue;
      for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) {
        let shines = false;
        for (let k = 0; k < 9 && !shines; k++) {
          const s = clamp((i + ((k % 3) - 1) * 0.7) / (w - 1), 0, 1), t = clamp((j + (floor(k / 3) - 1) * 0.7) / (h - 1), 0, 1), x = f[0] + f[3] * s + f[6] * t + f[9] * 0.01, y = f[1] + f[4] * s + f[7] * t + f[10] * 0.01, z = f[2] + f[5] * s + f[8] * t + f[11] * 0.01;
          shines = !trace(x, y, z, ...SUN, 60, true) && !blocked(x, y, z, ...SUN, 60, true);
        }
        if (!shines) continue;
        for (let b = max(0, j - 1); b <= min(h - 1, j + 1); b++) for (let a = max(0, i - 1); a <= min(w - 1, i + 1); a++) sunny[(y0 + b) * WIDE + x0 + a] = 255;
      }
    }
  };
}

/* ---------- the room as plain lists of numbers ---------- */

const linear = (c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
const hex = (text) => [1, 3, 5].map((i) => linear(parseInt(text.slice(i, i + 2), 16) / 255));

/** Changes when the furniture, its colors, or the way its light is computed change. */
export function recipe({ still }) {
  const hash = createHash('sha256');
  for (const file of ['light.mjs', 'office.mjs', 'room.mjs', 'shapes.mjs', 'trace.mjs', 'valley.mjs']) hash.update(readFileSync(new URL(file, HERE), 'utf8').replaceAll('\r\n', '\n'));
  for (const { geometry: { attributes: { position, color } }, material } of still) {
    // In steps of 2 mm. The shift keeps round sizes away from the edge between two steps, where the last digit of a sine would decide.
    hash.update(Int16Array.from(position.array, (v) => Math.round(v * 500 + 0.137)));
    if (color) hash.update(color.array);
    hash.update(`${material.color.getHexString()} ${mainColor(material)} ${material.metalness}`);
  }
  return hash.digest('hex').slice(0, 16);
}
const mainColor = (material) => material.userData.mean ?? material.map?.image.color ?? '#ffffff';

/** How far apart the saved dots of light are on a side, in meters. */
function fineness({ corner, across, along, facing }) {
  const big = max(across.length(), along.length());
  if (facing.y > 0.9 && corner.y < 0.1) return 0.04;
  return big > 10 ? 0.08 : big > 3 ? 0.06 : big > 0.5 ? 0.022 : 0.03;
}

if (isMainThread && process.argv[1] === fileURLToPath(import.meta.url)) {
  const { office } = await import('./office.mjs'), { valley } = await import('./valley.mjs'), { ONE, STEP } = await import('../web/light.js');
  const quick = process.argv.includes('--quick'), began = performance.now(), say = (text) => console.log(`${((performance.now() - began) / 1000).toFixed(1)} s: ${text}`);
  const { kit, still } = await office(), list = { at: [], facing: [], color: [], glow: [], index: [], kind: [], dot: [], slot: [], side: [] }, first = new Map(), floats = (n) => new Float32Array(new SharedArrayBuffer(n * 4));
  // Every point of the furniture. Round shapes keep their light at the points, flat sides in a picture.
  const points = [];
  for (const mesh of still) {
    const { geometry: { attributes: { position, normal, color, spot }, index }, material: m } = mesh, base = m.isMeshBasicMaterial ? [0, 0, 0] : hex(mainColor(m)).map((v, k) => v * m.color.toArray()[k] * (1 - 0.6 * (m.metalness ?? 0))), glass = m.transparent, leaf = m.side === 2 ? 1 : 0;
    const from = list.kind.length, screen = m.isMeshBasicMaterial && m.map ? 0.1 : 0;
    first.set(mesh, from);
    for (let i = 0; i < position.count; i++) {
      list.at.push(position.getX(i), position.getY(i), position.getZ(i));
      list.facing.push(normal.getX(i), normal.getY(i), normal.getZ(i));
      const own = base.map((v, k) => v * (color?.getComponent(i, k) ?? 1)), gray = own[0] * 0.3 + own[1] * 0.6 + own[2] * 0.1;
      list.color.push(...own.map((v) => v * 0.65 + gray * 0.35)); // strong colors would tint everything near them
      list.glow.push(...(normal.getY(i) < -0.99 && position.getY(i) > 4.94 ? CEILING : [screen, screen, screen]));
      list.kind.push(leaf);
      list.dot.push(-1, -1);
      list.slot.push(spot.getX(i) < 0 ? points.push(from + i) - 1 : -1);
    }
    if (!glass && !(m.isMeshBasicMaterial && !m.map)) for (const n of index.array) list.index.push(n + from);
  }
  const sides = kit.sides.map((side) => ({ ...side, from: side.from + first.get(side.mesh), last: side.last + first.get(side.mesh), glass: side.mesh.material.transparent })), owner = new Int32Array(list.kind.length).fill(-1);
  sides.forEach(({ from, last }, n) => owner.fill(n, from, last + 1));
  const at = sharedCopy(Float32Array, list.at), index = sharedCopy(Uint32Array, list.index);
  const room = { at, index, tree: buildTree(at, index), facing: sharedCopy(Float32Array, list.facing), color: sharedCopy(Float32Array, list.color), glow: sharedCopy(Float32Array, list.glow), kind: sharedCopy(Uint8Array, list.kind), dot: sharedCopy(Float32Array, list.dot), slot: sharedCopy(Int32Array, list.slot), sideOf: sharedCopy(Int32Array, Array.from({ length: index.length / 3 }, (_, t) => owner[index[t * 3]])), floor: sides.findIndex(({ across, along }) => across.length() > 19.9 && along.length() > 19.9) };
  say(`${list.kind.length} points, ${index.length / 3} triangles, ${sides.length} flat sides`);

  // Give every side that shows a rectangle in the picture. The first dot stays white, for round shapes.
  const seen = sharedCopy(Uint8Array, new Uint8Array(sides.length));
  await share(import.meta.url, { task: 'visible', room, seen }, quick ? 2e6 : 2e7);
  const places = new Uint16Array(sides.length * 4), order = [];
  sides.forEach((side, n) => {
    if (side.glass || (!seen[n] && side.across.length() * side.along.length() > 0.02)) return;
    side.size = fineness(side) * (quick ? 2 : 1);
    order.push({ n, w: max(2, Math.ceil(side.across.length() / side.size - 0.01) + 1), h: max(2, Math.ceil(side.along.length() / side.size - 0.01) + 1) });
  });
  let x = 1, y = 0, tall = 1;
  for (const { n, w, h } of order.sort((a, b) => b.h - a.h || b.w - a.w || a.n - b.n)) {
    if (x + w > WIDE) [x, y, tall] = [0, y + tall, 0];
    places.set([x, y, w, h], n * 4);
    x += w;
    tall = max(tall, h);
  }
  const high = y + tall, dots = WIDE * high, lampAt = kit.lamps.map((lamp) => lamp.toArray());
  // Vertices of flat sides know their dot; round shapes come after the picture.
  for (const { n } of order) {
    const { from, last, mesh } = sides[n], [px, py, w, h] = places.subarray(n * 4, n * 4 + 4), { spot } = mesh.geometry.attributes;
    for (let i = from; i <= last; i++) room.dot.set([px + spot.getX(i - first.get(mesh)) * (w - 1), py + spot.getY(i - first.get(mesh)) * (h - 1)], i * 2);
  }
  for (let i = 0; i < room.slot.length; i++) if (room.slot[i] >= 0) room.slot[i] += dots; else if (room.dot[i * 2] < 0) room.slot[i] = dots + points.length;
  say(`${order.length} sides show, ${WIDE} x ${high} dots, ${points.length} points of round shapes`);

  const spots = [], frames = floats(order.length * 12), rects = floats(order.length * 5);
  order.forEach(({ n, w, h }, k) => {
    const { corner: c, across: a, along: b, facing: f, size } = sides[n], [px, py] = places.subarray(n * 4);
    frames.set([...c, ...a, ...b, ...f], k * 12);
    rects.set([px, py, w, h, size], k * 5);
    for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) {
      const s = clamp(i / (w - 1), 0.02 / w, 1 - 0.02 / w), t = clamp(j / (h - 1), 0.02 / h, 1 - 0.02 / h);
      spots.push(c.x + a.x * s + b.x * t + f.x * 0.004, c.y + a.y * s + b.y * t + f.y * 0.004, c.z + a.z * s + b.z * t + f.z * 0.004, f.x, f.y, f.z, 0, (py + j) * WIDE + px + i);
    }
  });
  points.forEach((p, i) => { const n = list.facing.slice(p * 3, p * 3 + 3), leaf = list.kind[p]; spots.push(...[0, 1, 2].map((k) => list.at[p * 3 + k] + (leaf ? 0 : n[k] * 0.004)), ...n, leaf, dots + i); });
  const v = valley(), out = { at: sharedCopy(Float32Array, v.at), index: sharedCopy(Uint32Array, v.index) };
  const scene = { ...out, facing: sharedCopy(Float32Array, v.facing), color: sharedCopy(Float32Array, v.color), kind: sharedCopy(Uint8Array, v.kind), tree: buildTree(out.at, out.index) };
  const porch = v.parts.findIndex(({ name }) => name === 'terrace'), terrace = buildTree(out.at, out.index.slice(v.parts[porch].from * 3, (v.parts[porch + 1]?.from ?? v.index.length / 3) * 3)), viewSize = 96, outside = floats(viewSize * viewSize * 3);
  await share(import.meta.url, { task: 'view', scene, size: viewSize, out: outside }, viewSize * viewSize);
  say('light from outside');

  const total = dots + points.length + 1, near = floats(total), bad = sharedCopy(Uint8Array, new Uint8Array(total)), sun = [1, 0.515, 0.188].map((c) => (c * 6.2) / PI);
  const shared = { room, terrace, spots: sharedCopy(Float32Array, spots), near, bad, view: outside, viewSize, lamps: lampAt, sun };
  // Round shapes: smooth the light between neighbors that face the same way. Points inside other furniture take the light of the points they touch.
  const same = new Map(), twins = points.map((p) => { const key = [0, 1, 2].map((k) => `${Math.round(list.at[p * 3 + k] * 2000)},${Math.round(list.facing[p * 3 + k] * 50)}`).join(); if (!same.has(key)) same.set(key, same.size); return same.get(key); });
  function smoothPoints(light) {
    const n = same.size, value = new Float64Array(n * 3), count = new Float64Array(n), facing = new Float32Array(n * 3);
    points.forEach((p, i) => { const s = twins[i]; facing.set(list.facing.slice(p * 3, p * 3 + 3), s * 3); if (bad[dots + i]) return; count[s]++; for (let k = 0; k < 3; k++) value[s * 3 + k] += light[(dots + i) * 3 + k]; });
    for (let s = 0; s < n; s++) if (count[s]) for (let k = 0; k < 3; k++) value[s * 3 + k] /= count[s];
    for (let pass = 0; pass < 6; pass++) {
      const sum = new Float64Array(n * 3), all = new Float64Array(n);
      for (let t = 0; t < index.length; t += 3) for (let e = 0; e < 3; e++) {
        const [a, b] = [index[t + e], index[t + ((e + 1) % 3)]].map((p) => room.slot[p] - dots);
        if (a < 0 || b < 0 || a >= points.length || b >= points.length) continue;
        for (const [to, from] of [[twins[a], twins[b]], [twins[b], twins[a]]]) {
          const alike = facing[to * 3] * facing[from * 3] + facing[to * 3 + 1] * facing[from * 3 + 1] + facing[to * 3 + 2] * facing[from * 3 + 2], much = count[to] ? (pass < 2 && alike > 0.8 ? alike ** 8 * 0.25 : 0) : 1;
          if (!count[from] || !much) continue;
          all[to] += much;
          for (let k = 0; k < 3; k++) sum[to * 3 + k] += value[from * 3 + k] * much;
        }
      }
      for (let s = 0; s < n; s++) if (all[s]) { const own = count[s] ? 1 : 0; for (let k = 0; k < 3; k++) value[s * 3 + k] = (value[s * 3 + k] * own + sum[s * 3 + k]) / (own + all[s]); count[s] ||= 1; }
    }
    points.forEach((_, i) => { const s = twins[i]; for (let k = 0; k < 3; k++) light[(dots + i) * 3 + k] = count[s] ? value[s * 3 + k] : 0.05; });
  }
  let before = floats(total * 3).fill(0.12);
  for (const samples of quick ? [16, 48] : [32, 48, 256]) {
    const raw = floats(total * 3), after = floats(total * 3);
    await share(import.meta.url, { ...shared, task: 'gather', before, after: raw, samples }, spots.length / 8);
    after.set(raw);
    await share(import.meta.url, { task: 'soften', rects, before: raw, after, near, bad }, order.length, 60);
    smoothPoints(after);
    before = after;
    say(`${samples} rays from ${spots.length / 8} places`);
  }

  // The light in the air, for people and other things that move
  const [nx, ny, nz] = AIR.size, count = nx * ny * nz, air = floats(count * 12), airSpots = [], airBad = sharedCopy(Uint8Array, new Uint8Array(count));
  for (let k = 0; k < nz; k++) for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) airSpots.push(AIR.from[0] + i * AIR.step[0], AIR.from[1] + j * AIR.step[1], AIR.from[2] + k * AIR.step[2], 0, 1, 0, 3, airSpots.length / 8);
  await share(import.meta.url, { ...shared, task: 'gather', spots: sharedCopy(Float32Array, airSpots), before, after: before, bad: airBad, near: floats(count), samples: quick ? 256 : 2048, air }, count);
  for (let pass = 0; pass < 3; pass++) for (let i = 0; i < count; i++) {
    if (!airBad[i]) continue;
    const c = [i % nx, floor(i / nx) % ny, floor(i / nx / ny)], around = [[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]].map((d) => c.map((v, a) => v + d[a])).filter((p) => p.every((v, a) => v >= 0 && v < AIR.size[a])).map(([a, b, d]) => (d * ny + b) * nx + a).filter((p) => !airBad[p]);
    if (!around.length) continue;
    for (let k = 0; k < 12; k++) air[i * 12 + k] = around.reduce((sum, p) => sum + air[p * 12 + k], 0) / around.length;
    airBad[i] = 0;
  }
  const sunny = sharedCopy(Uint8Array, new Uint8Array(dots));
  await share(import.meta.url, { task: 'reach', room, terrace, rects, frames, sunny }, order.length, 60);
  say('light in the air');

  const level = (value) => clamp(Math.round(Math.log2(max(value, 1e-6)) / STEP) + ONE, 0, 255), picture = new Uint8Array(dots * 4), round = new Uint8Array(points.length * 4), lean = new Int16Array(count * 12);
  for (let i = 0; i < dots; i++) picture.set([0, 1, 2].map((k) => level(before[i * 3 + k])).concat(sunny[i]), i * 4);
  picture.set([ONE, ONE, ONE, 255], 0);
  points.forEach((_, i) => {
    const l = before.subarray((dots + i) * 3, (dots + i) * 3 + 3), top = clamp(max(l[0], l[1], l[2]), 0.004, 4), much = Math.ceil(sqrt(top / 4) * 255), whole = (much / 255) ** 2 * 4;
    round.set([...l].map((c) => clamp(Math.round((c / whole) * 255), 1, 255)).concat(much), i * 4);
  });
  for (let i = 0; i < count; i++) for (let c = 0; c < 3; c++) for (let k = 0; k < 4; k++) lean[(c * count + i) * 4 + k] = clamp(Math.round(air[i * 12 + c * 4 + k] * 2048), -32768, 32767);
  const steps = (numbers, width) => { const less = numbers.slice(); for (let i = numbers.length - 1; i >= width; i--) less[i] = numbers[i] - numbers[i - width]; return Buffer.from(less.buffer, less.byteOffset, less.byteLength); };
  const head = Buffer.from(JSON.stringify({ recipe: recipe({ still }), quick, sides: sides.length, points: list.kind.length, round: points.length, wide: WIDE, high, air: AIR })), size = Buffer.alloc(4);
  size.writeUInt32LE(head.length);
  const packed = gzipSync(Buffer.concat([size, head, Buffer.alloc((4 - (head.length % 4)) % 4), steps(places, 4), steps(round, 4), steps(picture, 4), steps(lean, 4)]), { level: 9 });
  writeFileSync(OUT, packed);
  say(`saved ${Math.round(packed.length / 1024)} KB`);
}
