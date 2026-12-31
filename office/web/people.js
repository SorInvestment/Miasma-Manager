// People. Each one is a single smooth surface with bones inside, so the graphics chip draws it in one go.
// Clothes, hands, and heads are described as rounded shapes that melt together, then turned into triangles.
import * as T from 'three';
import { canvasTex, rng } from './kit.js';

const { abs, atan2, cos, floor, max, min, PI, sin, sqrt } = Math;
const clamp = (t, a = 0, b = 1) => min(b, max(a, t));
const smooth = (a, b, x) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); };

/* ---------- shapes: each is a function that returns the distance to its surface ---------- */

const limb = ([ax, ay, az], [bx, by, bz], ra, rb = ra) => {
  const dx = bx - ax, dy = by - ay, dz = bz - az, l = dx * dx + dy * dy + dz * dz;
  return (x, y, z) => {
    const px = x - ax, py = y - ay, pz = z - az, t = clamp((px * dx + py * dy + pz * dz) / l);
    return sqrt((px - dx * t) ** 2 + (py - dy * t) ** 2 + (pz - dz * t) ** 2) - ra - (rb - ra) * t;
  };
};
const egg = ([cx, cy, cz], [rx, ry, rz]) => (x, y, z) => {
  const px = (x - cx) / rx, py = (y - cy) / ry, pz = (z - cz) / rz, a = sqrt(px * px + py * py + pz * pz);
  return a < 1e-6 ? -min(rx, ry, rz) : (a * (a - 1)) / sqrt((px / rx) ** 2 + (py / ry) ** 2 + (pz / rz) ** 2);
};
const melt = (a, b, k) => { const h = max(k - abs(a - b), 0) / k; return min(a, b) - (h * h * k) / 4; };
const carve = (a, b, k) => -melt(-a, b, k); // a without b
const trim = (a, b, k) => -melt(-a, -b, k); // only where both are
const blend = (shapes, k) => (x, y, z) => {
  let d = shapes[0](x, y, z);
  for (let i = 1; i < shapes.length; i++) d = melt(d, shapes[i](x, y, z), k);
  return d;
};
/** Move a shape to where a bone is. */
const on = (bone, shape) => {
  const e = bone.matrixWorld.clone().invert().elements;
  return (x, y, z) => shape(e[0] * x + e[4] * y + e[8] * z + e[12], e[1] * x + e[5] * y + e[9] * z + e[13], e[2] * x + e[6] * y + e[10] * z + e[14]);
};

/** The slope of a distance function, which is also the direction its surface faces. */
function slope(f, x, y, z, e = 0.0012) {
  const gx = f(x + e, y, z) - f(x - e, y, z), gy = f(x, y + e, z) - f(x, y - e, z), gz = f(x, y, z + e) - f(x, y, z - e);
  const l = sqrt(gx * gx + gy * gy + gz * gz) || 1;
  return [gx / l, gy / l, gz / l, l / (2 * e)];
}

/** Turn a shape into triangles: one point in every little cube that the surface crosses. */
function triangles(f, lo, hi, cell) {
  const [nx, ny, nz] = lo.map((from, i) => Math.ceil((hi[i] - from) / cell) + 2), row = nx, slab = nx * ny;
  const value = new Float32Array(slab * nz), id = new Int32Array(slab * nz).fill(-1), points = [], normals = [], index = [];
  const at = (i, j, k) => f(lo[0] + (i - 0.5) * cell, lo[1] + (j - 0.5) * cell, lo[2] + (k - 0.5) * cell), B = 4;
  // Most of the box is far from the surface, so first look at the middle of each block.
  for (let c = 0; c < nz; c += B) for (let b = 0; b < ny; b += B) for (let a = 0; a < nx; a += B) {
    const far = at(a + 1.5, b + 1.5, c + 1.5), skip = abs(far) > cell * 4;
    for (let k = c; k < min(c + B, nz); k++) for (let j = b; j < min(b + B, ny); j++) for (let i = a; i < min(a + B, nx); i++) value[i + row * j + slab * k] = skip ? far : at(i, j, k);
  }
  const corner = [0, 1, row, row + 1, slab, slab + 1, slab + row, slab + row + 1];
  for (let k = 0; k < nz - 1; k++) for (let j = 0; j < ny - 1; j++) for (let i = 0; i < nx - 1; i++) {
    const n = i + row * j + slab * k;
    let inside = 0;
    for (const c of corner) inside += value[n + c] < 0;
    if (inside === 0 || inside === 8) continue;
    let x = 0, y = 0, z = 0, count = 0;
    for (let a = 0; a < 8; a++) for (let bit = 1; bit < 8; bit <<= 1) {
      if (a & bit) continue;
      const va = value[n + corner[a]], vb = value[n + corner[a | bit]];
      if (va < 0 === vb < 0) continue;
      const t = va / (va - vb);
      x += (a & 1) + (bit === 1 ? t : 0); y += ((a >> 1) & 1) + (bit === 2 ? t : 0); z += (a >> 2) + (bit === 4 ? t : 0);
      count++;
    }
    let p = [lo[0] + (i - 0.5 + x / count) * cell, lo[1] + (j - 0.5 + y / count) * cell, lo[2] + (k - 0.5 + z / count) * cell], g;
    // Slide the point onto the real surface, so few triangles still look round.
    for (let step = 0; step < 2; step++) {
      g = slope(f, ...p);
      const move = clamp(f(...p) / max(g[3], 0.3), -cell * 0.6, cell * 0.6);
      p = [p[0] - g[0] * move, p[1] - g[1] * move, p[2] - g[2] * move];
    }
    g = slope(f, ...p);
    id[n] = points.length / 3;
    points.push(...p);
    normals.push(g[0], g[1], g[2]);
  }
  const quad = (a, b, c, d, flip) => index.push(...(flip ? [a, c, b, a, d, c] : [a, b, c, a, c, d]));
  for (let k = 1; k < nz - 1; k++) for (let j = 1; j < ny - 1; j++) for (let i = 1; i < nx - 1; i++) {
    const n = i + row * j + slab * k, inside = value[n] < 0;
    if (inside !== value[n + 1] < 0) quad(id[n - row - slab], id[n - slab], id[n], id[n - row], !inside);
    if (inside !== value[n + row] < 0) quad(id[n - 1 - slab], id[n - 1], id[n], id[n - slab], !inside);
    if (inside !== value[n + slab] < 0) quad(id[n - 1 - row], id[n - row], id[n], id[n - 1], !inside);
  }
  return { points, normals, index };
}

/* ---------- bones ---------- */

const BONES = { body: 0, head: 1, arm: [2, 3], fore: [4, 5], leg: [6, 7], knee: [8, 9] };
const SIDES = [-1, 1];

function skeleton(seated) {
  const bone = (parent, x, y, z, rx = 0, rz = 0) => {
    const b = new T.Bone();
    b.position.set(x, y, z);
    b.rotation.set(rx, 0, rz);
    parent?.add(b);
    return b;
  };
  const body = bone(null, 0, seated ? -0.4 : 0, 0), head = bone(body, 0, 1.55, 0);
  const arms = SIDES.map((s) => bone(body, s * 0.18, 1.346, -0.004, seated ? -0.745 : 0, s * 0.17));
  const fore = SIDES.map((s, i) => bone(arms[i], 0, -0.29, 0, seated ? -1.3 : -0.24, seated ? -s * 0.4 : -s * 0.05));
  const legs = SIDES.map((s) => bone(body, s * 0.088, 0.9, 0, seated ? -1.5 : 0, seated ? s * 0.09 : s * 0.02));
  const knees = SIDES.map((s, i) => bone(legs[i], 0, -0.43, 0, seated ? 1.45 : 0, seated ? 0 : -s * 0.02));
  body.updateMatrixWorld(true);
  return { body, head, arms, fore, legs, knees, list: [body, head, ...arms, ...fore, ...legs, ...knees] };
}

/* ---------- the body ---------- */

const add = (a, ...more) => more.reduce((sum, [v, n]) => [sum[0] + v[0] * n, sum[1] + v[1] * n, sum[2] + v[2] * n], a);

/** Palm, four fingers, and a thumb. f points along the fingers, n out of the palm, t to the thumb. */
function hand(wrist, f, n, t, curl) {
  const shapes = [];
  [0.066, 0.075, 0.07, 0.055].forEach((length, j) => {
    const side = (1.5 - j) * 0.0185, base = add(wrist, [f, 0.09 - abs(j - 1.2) * 0.004], [t, side]);
    shapes.push(limb(add(wrist, [f, 0.012], [t, side * 0.62]), base, 0.0165, 0.0112));
    const bend = (a) => [f[0] * cos(a) + n[0] * sin(a), f[1] * cos(a) + n[1] * sin(a), f[2] * cos(a) + n[2] * sin(a)];
    const middle = add(base, [bend(curl * 0.45), length * 0.55]);
    shapes.push(limb(base, middle, 0.0098, 0.0088), limb(middle, add(middle, [bend(curl * 1.5), length * 0.5]), 0.0088, 0.0076));
  });
  const heel = add(wrist, [f, 0.02], [t, 0.018], [n, 0.004]), joint = add(wrist, [f, 0.06], [t, 0.048], [n, 0.012]);
  shapes.push(limb(heel, joint, 0.0155, 0.0112), limb(joint, add(joint, [f, 0.034], [t, 0.006], [n, 0.004]), 0.0108, 0.0086));
  return blend(shapes, 0.009);
}

function head() {
  const face = blend([
    egg([0, 0.108, -0.01], [0.101, 0.118, 0.112]),
    egg([0, 0.05, 0.016], [0.09, 0.082, 0.086]),
    limb([-0.026, -0.006, 0.054], [0.026, -0.006, 0.054], 0.037),
    egg([-0.048, 0.046, 0.052], [0.04, 0.036, 0.036]), egg([0.048, 0.046, 0.052], [0.04, 0.036, 0.036]),
  ], 0.04);
  const nose = limb([0, 0.084, 0.1], [0, 0.058, 0.116], 0.0085, 0.0145);
  const ears = SIDES.map((s) => {
    const ear = egg([s * 0.104, 0.062, -0.006], [0.013, 0.033, 0.021]), hollow = egg([s * 0.119, 0.066, 0.002], [0.01, 0.02, 0.011]);
    return (x, y, z) => carve(ear(x, y, z), hollow(x, y, z), 0.008);
  });
  return (x, y, z) => {
    let d = melt(face(x, y, z), nose(x, y, z), 0.016);
    for (const ear of ears) d = melt(d, ear(x, y, z), 0.012);
    return d;
  };
}

/** Everything a person wears or is made of, as shapes around the bones, with the size of the little cubes for each. */
function parts(bones, seated) {
  const { body, head: skull, arms, fore, legs, knees } = bones;
  const torso = on(body, blend([
    egg([0, 1.245, 0.004], [0.16, 0.16, 0.112]),
    egg([0, 1.07, 0.006], [0.138, 0.17, 0.106]),
    egg([0, 0.955, 0.002], [0.152, 0.115, 0.118]),
    ...SIDES.map((s) => limb([s * 0.02, 1.4, -0.008], [s * 0.15, 1.345, -0.004], 0.052, 0.054)),
    limb([0, 1.36, -0.006], [0, 1.47, -0.004], 0.084, 0.056),
  ], 0.06));
  const hem = seated ? 0.9 : 0.862;
  const sleeves = SIDES.map((s, i) => {
    const upper = on(arms[i], limb([0, 0, 0], [0, -0.29, 0], 0.0595, 0.0485)), lower = on(fore[i], limb([0, 0, 0], [0, -0.205, 0], 0.0485, 0.0385));
    const band = limb([0, -0.2, 0], [0, -0.226, 0], 0.0405), cuff = on(fore[i], (x, y, z) => max(band(x, y, z), -0.232 - y, y + 0.196));
    return (x, y, z) => min(melt(upper(x, y, z), lower(x, y, z), 0.008), cuff(x, y, z));
  });
  // Sleeves only melt into the sweater near the shoulder. Lower down they just touch it.
  const shoulderY = 1.346 + body.position.y, neckline = on(body, (x, y, z) => y - 1.466 + z * 0.18);
  const top = (x, y, z) => {
    let d = max(torso(x, y, z), hem + body.position.y - y + 0.006 * sin(atan2(x, z) * 5), neckline(x, y, z));
    for (const sleeve of sleeves) d = melt(d, sleeve(x, y, z), 0.012 + 0.048 * smooth(0.2, 0.05, abs(shoulderY - y) + max(0, abs(z) - 0.07)));
    return d;
  };
  const hips = on(body, egg([0, 0.9, 0], [0.152, 0.112, 0.112]));
  const trousers = SIDES.map((s, i) => {
    const thigh = on(legs[i], limb([0, 0.0, 0], [0, -0.43, 0.004], 0.0895, 0.0665)), shin = on(knees[i], limb([0, 0, 0.004], [0, -0.38, 0], 0.0665, 0.06));
    const floor = on(knees[i], (x, y) => -0.402 - y);
    return (x, y, z) => max(melt(thigh(x, y, z), shin(x, y, z), 0.008), floor(x, y, z));
  });
  const bottoms = (x, y, z) => melt(hips(x, y, z), melt(trousers[0](x, y, z), trousers[1](x, y, z), 0.01), 0.05);
  const shoe = blend([limb([0, -0.414, -0.045], [0, -0.436, 0.115], 0.0445, 0.0395), limb([0, -0.4, -0.02], [0, -0.36, -0.012], 0.04)], 0.03);
  const uppers = knees.map((bone) => on(bone, (x, y, z) => max(shoe(x, y, z), -0.45 - y)));
  const hands = fore.map((bone, i) => {
    const s = SIDES[i];
    return on(bone, seated ? hand([0, -0.222, 0], [0, -0.842, -0.539], [0, 0.539, -0.842], [-s, 0, 0], 0.75) : hand([0, -0.222, 0], [0, -1, 0], [-s, 0, 0], [0, 0, 1], 0.55));
  });
  const face = head(), neck = on(body, limb([0, 1.42, -0.014], [0, 1.57, 0], 0.056, 0.05));
  const raised = on(skull, face), skin = (x, y, z) => melt(raised(x, y, z), neck(x, y, z), 0.03);
  return { top, bottoms, uppers, hands, skin, face };
}

/** Join rings of points, each [x, y, z, and the direction it faces]. */
function rings(list) {
  const n = list[0].length, points = list.flat().flatMap((p) => p.slice(0, 3)), normals = list.flat().flatMap((p) => p.slice(3)), index = [];
  for (let r = 0; r < list.length - 1; r++) for (let i = 0; i < n - 1; i++) {
    const a = r * n + i, b = a + n;
    index.push(a, a + 1, b, a + 1, b + 1, b);
  }
  return { points, normals, index };
}
const circle = (n, make) => Array.from({ length: n + 1 }, (_, i) => make((i / n) * 2 * PI));

const collar = () => rings(circle(8, (b) => circle(32, (a) => {
  const r = 0.0635 + 0.0105 * cos(b), z = cos(a) * r * 0.96 - 0.004;
  return [sin(a) * r, 1.468 - z * 0.18 + sin(b) * 0.019, z, sin(a) * cos(b), sin(b), cos(a) * cos(b)];
})));

const sole = () => rings([[1, -0.47, -1, 0], [0.006, -0.47, -1, 0], [0.006, -0.47, -0.7, 0.7], [0, -0.465, 0, 1], [0, -0.448, 0, 1], [0.006, -0.442, 0.7, 0.7], [0.03, -0.441, 1, 0]].map(([inset, y, up, out]) => circle(28, (a) => {
  const toe = cos(a) > 0, half = toe ? 0.044 : 0.047, reach = inset === 1 ? 0 : half - inset;
  return [sin(a) * reach, y, (toe ? 0.12 : -0.05) * (inset === 1 ? 0 : 1) + cos(a) * reach, sin(a) * out, up, cos(a) * out];
})));

/** How much a point is hidden by the rest of the body, from 0 (dark corner) to 1 (open). */
function openness(all, [x, y, z], [nx, ny, nz]) {
  let open = 1;
  for (const [gap, weight] of [[0.012, 0.34], [0.03, 0.3], [0.065, 0.26], [0.12, 0.2]]) open -= weight * clamp((gap - all(x + nx * gap, y + ny * gap, z + nz * gap)) / gap);
  return clamp(open, 0.25, 1);
}

const cache = {};
/** The body in the pose it rests in. Everyone who sits shares one, and only the colors and hair differ. */
function bodyParts(seated) {
  if (cache[seated]) return cache[seated];
  const bones = skeleton(seated), p = parts(bones, seated), { body, arms, fore, legs, knees } = bones;
  const all = (x, y, z) => min(p.top(x, y, z), p.bottoms(x, y, z), p.skin(x, y, z), p.hands[0](x, y, z), p.hands[1](x, y, z), p.uppers[0](x, y, z), p.uppers[1](x, y, z));
  const lift = body.position.y, front = seated ? 0.52 : 0.2, out = [];
  const inverse = bones.list.map((bone) => bone.matrixWorld.clone().invert()), v = new T.Vector3();
  const segment = (bone, length) => { const e = new T.Vector3(0, length, 0).applyMatrix4(bone.matrixWorld), o = new T.Vector3().setFromMatrixPosition(bone.matrixWorld); return limb(o.toArray(), e.toArray(), 0); };
  // The middle line of each bone decides which bones move a point.
  const lines = [on(body, limb([0, 0.95, 0], [0, 1.4, 0], 0)), null, ...arms.map((b) => segment(b, -0.29)), ...fore.map((b) => segment(b, -0.4)), ...legs.map((b) => segment(b, -0.43)), ...knees.map((b) => segment(b, -0.46))];
  const add = (name, { points, normals, index }, movers) => {
    const count = points.length / 3;
    const uv = [], open = [], skinIndex = [], skinWeight = [];
    for (let i = 0; i < count; i++) {
      const at = points.slice(i * 3, i * 3 + 3), [index4, weight4] = movers(...at);
      open.push(openness(all, at, normals.slice(i * 3, i * 3 + 3)));
      skinIndex.push(...index4);
      skinWeight.push(...weight4);
      v.fromArray(at).applyMatrix4(inverse[index4[0]]);
      uv.push(abs(atan2(v.x, v.z)) * (index4[0] === 0 ? 0.14 : 0.05), v.y);
    }
    out.push({ name, points, normals, index, uv, open, skinIndex, skinWeight });
  };
  const only = (bone) => () => [[bone, 0, 0, 0], [1, 0, 0, 0]];
  /** Share a point between the nearest bones, so elbows and knees bend smoothly. */
  const near = (list, reach, widths = {}) => (x, y, z) => {
    const found = list.map((bone) => [bone, lines[bone](x, y, z) - (widths[bone] ?? 0)]).sort((a, b) => a[1] - b[1]).slice(0, 3), best = found[0][1];
    const weights = found.map(([, d]) => max(0, 1 - (d - best) / reach) ** 2), sum = weights.reduce((a, b) => a + b);
    return [[...found.map(([bone]) => bone), 0], [...weights.map((w) => w / sum), 0]];
  };
  const half = (list) => (x, y, z) => (x < 0 ? list[0] : list[1])(x, y, z);
  const [armL, armR] = BONES.arm, [foreL, foreR] = BONES.fore, [legL, legR] = BONES.leg, [kneeL, kneeR] = BONES.knee;
  const sleeve = half([near([0, armL, foreL], 0.055, { 0: 0.105 }), near([0, armR, foreR], 0.055, { 0: 0.105 })]);
  /** Move simple shapes to their bone. */
  const place = ({ points, normals, index }, bone) => {
    const g = new T.BufferGeometry().setAttribute('position', new T.Float32BufferAttribute(points, 3)).setAttribute('normal', new T.Float32BufferAttribute(normals, 3)).applyMatrix4(bone.matrixWorld);
    return { points: [...g.attributes.position.array], normals: [...g.attributes.normal.array], index };
  };
  add('top', triangles(p.top, [-0.38, 0.84 + lift, -0.16], [0.38, 1.5 + lift, front], 0.0245), sleeve);
  add('bottoms', triangles(p.bottoms, [-0.3, seated ? -0.02 : 0.02, -0.16], [0.3, 1.02 + lift, seated ? 0.62 : 0.16], 0.0275), half([near([0, legL, kneeL], 0.06, { 0: 0.075 }), near([0, legR, kneeR], 0.06, { 0: 0.075 })]));
  [0, 1].forEach((i) => {
    const foot = v.set(0, -0.43, 0.03).applyMatrix4(knees[i].matrixWorld).toArray(), knee = BONES.knee[i];
    add('shoes', triangles(p.uppers[i], [foot[0] - 0.08, foot[1] - 0.06, foot[2] - 0.15], [foot[0] + 0.08, foot[1] + 0.11, foot[2] + 0.17], 0.0175), only(knee));
    add('soles', place(sole(), knees[i]), only(knee));
    const palm = v.set(0, -0.3, seated ? -0.05 : 0).applyMatrix4(fore[i].matrixWorld).toArray();
    add('skin', triangles(p.hands[i], palm.map((at) => at - 0.13), palm.map((at) => at + 0.13), 0.0095), only(BONES.fore[i]));
  });
  const nod = (x, y) => { const w = smooth(1.47, 1.56, y - lift); return [[1, 0, 0, 0], [w, 1 - w, 0, 0]]; };
  add('skin', triangles(p.skin, [-0.14, 1.43 + lift, -0.15], [0.14, 1.8 + lift, 0.16], 0.0125), nod);
  add('trim', place(collar(), body), only(0));
  return (cache[seated] = { bones, out, face: p.face, lift });
}

/* ---------- faces and hair, measured from the head bone ---------- */

function hairShape(style) {
  const scalp = egg([0, 0.104, -0.012], [0.106, 0.124, 0.119]), r = rng(9);
  // The hairline: open in front, lower beside the ears.
  const open = (tilt, y, low) => (x, py, z) => max((py - y) * -cos(tilt) + (z - 0.02) * sin(tilt) - 1.1 * max(0, abs(x) - 0.062), low - py);
  if (style === 'curly') {
    const curls = [];
    for (let i = 0; i < 64; i++) {
      const up = 1 - (i + 0.5) / 50, turn = i * 2.4, ring = sqrt(max(0, 1 - up * up));
      if (up < -0.3) break;
      const x = sin(turn) * ring, z = cos(turn) * ring;
      if (z > 0.42 && up < 0.62) continue;
      curls.push(egg([x * 0.099, 0.108 + up * 0.119, z * 0.108 - 0.014], [1, 1, 1].map(() => 0.034 + r() * 0.008)));
    }
    return [blend(curls, 0.012), 0.0125];
  }
  const strands = (x, y, z, n, deep) => deep * abs(sin(atan2(x, z - 0.04) * n + y * 22));
  if (style === 'cap') {
    const crown = egg([0, 0.112, -0.012], [0.115, 0.124, 0.127]), dome = (x, y, z) => max(crown(x, y, z), 0.121 - y + z * 0.1);
    const front = egg([0, 0.128, 0.105], [0.085, 0.05, 0.1]), brim = (x, y, z) => max(front(x, y + z * 0.12 - 0.012, z), abs(y + z * 0.16 - 0.148) - 0.005) - 0.002;
    const button = egg([0, 0.236, -0.012], [0.012, 0.007, 0.012]);
    return [(x, y, z) => min(melt(dome(x, y, z), brim(x, y, z), 0.008), button(x, y, z)), 0.0115];
  }
  if (style === 'long') {
    const curtain = blend([egg([0, 0.06, -0.05], [0.118, 0.16, 0.085]), egg([0, -0.09, -0.06], [0.105, 0.12, 0.055])], 0.06), window = egg([0, 0.02, 0.105], [0.082, 0.125, 0.1]);
    return [(x, y, z) => carve(melt(scalp(x, y, z) - 0.012, curtain(x, y, z), 0.03) + strands(x, y, z, 17, 0.0022), window(x, y, z), 0.018), 0.0125];
  }
  if (style === 'bun') {
    const knot = egg([0, 0.235, -0.075], [0.05, 0.044, 0.048]), line = open(0.72, 0.105, 0);
    return [(x, y, z) => melt(trim(scalp(x, y, z) - 0.008 + strands(x, y, z, 21, 0.0018), line(x, y, z), 0.014), knot(x, y, z) + 0.002 * abs(sin(atan2(x, y - 0.235) * 6 + z * 60)), 0.014), 0.0115];
  }
  const quiff = blend([egg([0.012, 0.216, 0.045], [0.078, 0.036, 0.062]), egg([-0.03, 0.212, 0.0], [0.07, 0.04, 0.08])], 0.03), line = open(0.62, 0.115, 0.012);
  return [(x, y, z) => melt(trim(scalp(x, y, z) - 0.008, line(x, y, z), 0.014), quiff(x, y, z), 0.026) + strands(x, z * 0.6, y, 13, 0.002), 0.0115];
}

const hairs = {};
function hair(style) {
  if (hairs[style]) return hairs[style];
  const [shape, cell] = hairShape(style), made = triangles(shape, [-0.16, -0.26, -0.18], [0.16, 0.29, 0.22], cell * 1.25);
  const open = [];
  for (let i = 0; i < made.points.length; i += 3) open.push(openness(shape, made.points.slice(i, i + 3), made.normals.slice(i, i + 3)));
  return (hairs[style] = { ...made, open });
}

/** Find the front of the face, so eyes and brows sit exactly on the skin. */
const skinAt = (face, x, y) => { let z = 0.16; for (let i = 0; i < 30; i++) z -= face(x, y, z) * 0.8; return z; };

function features(face, m, p) {
  const list = [], put = (geometry, color, rough, matrix) => list.push([geometry, color, rough, matrix]);
  const tube = (points, radius) => new T.TubeGeometry(new T.CatmullRomCurve3(points.map(([x, y, out = 0]) => new T.Vector3(x, y, skinAt(face, x, y) + out))), 10, radius, 6);
  for (const s of SIDES) {
    const x = s * 0.038, z = skinAt(face, x, 0.08), turn = new T.Quaternion().setFromEuler(new T.Euler(0, s * 0.28, 0));
    const ball = new T.SphereGeometry(1, 12, 8), at = (dx, dy, dz, sx, sy, sz) => new T.Matrix4().compose(new T.Vector3(x + dx, 0.08 + dy, z + dz), turn, new T.Vector3(sx, sy, sz));
    put(ball, m.eye, 0.08, at(0, 0, -0.0045, 0.0118, 0.0155, 0.0085));
    put(ball, '#ffffff', 0.3, at(0.0035, 0.0055, 0.0035, 0.0026, 0.003, 0.0014));
    put(tube([[s * 0.0545, 0.0835, 0.001], [s * 0.049, 0.0945, 0.0015], [s * 0.038, 0.0985, 0.0015], [s * 0.027, 0.0945, 0.001]], 0.0021), m.eye, 0.6);
    put(tube([[s * 0.021, 0.1155, 0.001], [s * 0.037, 0.1235, 0.0015], [s * 0.057, 0.1175, 0.0005]], 0.0043), m.brow, 0.8);
  }
  put(tube([[-0.0245, 0.0215, -0.0006], [-0.013, 0.0165, -0.0002], [0, 0.0152], [0.013, 0.0165, -0.0002], [0.0245, 0.0215, -0.0006]], 0.0023), m.lip, 0.5);
  if (p.glasses) {
    for (const s of SIDES) {
      const x = s * 0.04, z = skinAt(face, x, 0.078) + 0.014, rim = new T.TorusGeometry(0.0285, 0.0024, 8, 28);
      put(rim, '#1d1a18', 0.35, new T.Matrix4().compose(new T.Vector3(x, 0.079, z), new T.Quaternion().setFromEuler(new T.Euler(0, s * 0.2, 0)), new T.Vector3(1.06, 0.9, 1)));
      put(new T.TubeGeometry(new T.CatmullRomCurve3([[0.069, 0.084, z - 0.006], [0.097, 0.083, 0.062], [0.11, 0.08, -0.008]].map(([side, y, back]) => new T.Vector3(s * side, y, back))), 6, 0.0022, 6), '#1d1a18', 0.35);
    }
    put(new T.TubeGeometry(new T.CatmullRomCurve3([[-0.012, 0.081], [0, 0.085], [0.012, 0.081]].map(([x, y]) => new T.Vector3(x, y, skinAt(face, x, y) + 0.008))), 6, 0.0022, 6), '#1d1a18', 0.35);
  }
  if (p.headphones) {
    const band = new T.TorusGeometry(0.124, 0.0075, 10, 32, PI);
    put(band, '#26211e', 0.5, new T.Matrix4().compose(new T.Vector3(0, 0.085, -0.012), new T.Quaternion(), new T.Vector3(1, 1.36, 1.6)));
    for (const s of SIDES) {
      put(new T.CylinderGeometry(0.036, 0.036, 0.024, 24), '#26211e', 0.55, new T.Matrix4().compose(new T.Vector3(s * 0.126, 0.066, -0.008), new T.Quaternion().setFromEuler(new T.Euler(0, 0, PI / 2)), new T.Vector3(1, 1, 1)));
      put(new T.CylinderGeometry(0.03, 0.03, 0.004, 24), m.accent, 0.4, new T.Matrix4().compose(new T.Vector3(s * 0.1395, 0.066, -0.008), new T.Quaternion().setFromEuler(new T.Euler(0, 0, PI / 2)), new T.Vector3(1, 1, 1)));
    }
  }
  return list;
}

/** A fine knit, only used to bend the light on clothes. */
const knit = () => {
  const size = 64, height = (x, y) => abs(sin(((x + (y % 2 ? 0.25 : 0)) / 1) * PI * 2)) * sin(((y * 2) % 1) * PI);
  return canvasTex(size, size, (c) => {
    const data = c.createImageData(size, size), h = (i, j) => height((((i + size) % size) / size) * 2, (((j + size) % size) / size) * 2);
    for (let j = 0; j < size; j++) for (let i = 0; i < size; i++) {
      const dx = (h(i - 1, j) - h(i + 1, j)) * 1.1, dy = (h(i, j - 1) - h(i, j + 1)) * 1.1, l = sqrt(dx * dx + dy * dy + 1);
      data.data.set([(dx / l) * 127 + 128, (dy / l) * 127 + 128, 255 / l, 255], (j * size + i) * 4);
    }
    c.putImageData(data, 0, 0);
  }, { repeat: true });
};

/** One material for everyone. The color of every point comes with its shape, and the fourth number is how rough it is. */
function material(k) {
  return k.mat('people', () => {
    const map = knit();
    map.colorSpace = T.NoColorSpace;
    map.repeat.set(1 / 0.011, 1 / 0.011);
    const m = new T.MeshStandardMaterial({ vertexColors: true, normalMap: map, normalScale: new T.Vector2(0.35, 0.35), envMapIntensity: 0.3 });
    m.onBeforeCompile = (s) => {
      s.fragmentShader = s.fragmentShader
        .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = vColor.a;')
        // Only cloth is knitted. Skin, shoes, and hair are smoother.
        .replace('#include <normal_fragment_maps>', 'vec3 plain = normal;\n#include <normal_fragment_maps>\nnormal = normalize(mix(plain, normal, step(.9, vColor.a)));');
    };
    return m;
  });
}

/** m: colors for skin, hair, top, bottoms, shoes, soles, trim, eye, lip, brow, accent */
export function human(k, p, m) {
  const { out, face, lift } = bodyParts(Boolean(p.seated)), bones = skeleton(Boolean(p.seated));
  const pos = [], nor = [], uv = [], col = [], ski = [], skw = [], idx = [], shade = new T.Color(), warm = new T.Color(m.skin).lerp(new T.Color('#c8452e'), 0.35);
  const ROUGH = { top: 0.96, bottoms: 0.93, skin: 0.58, shoes: 0.5, soles: 0.8, trim: 0.92 };
  const base = Object.fromEntries(Object.keys(ROUGH).map((name) => [name, new T.Color(m[name])]));
  const paint = (color, open, rough) => col.push(color.r * open, color.g * open, color.b * open, rough);
  for (const part of out) {
    const from = pos.length / 3;
    for (let i = 0; i < part.open.length; i++) {
      const x = part.points[i * 3], y = part.points[i * 3 + 1] - lift, z = part.points[i * 3 + 2];
      shade.copy(base[part.name]);
      if (part.name === 'skin' && y > 1.55) shade.lerp(warm, 0.55 * smooth(0.03, 0.006, sqrt((abs(x) - 0.052) ** 2 + (y - 1.593) ** 2)) * (z > 0.03) + 0.5 * smooth(0.02, 0.006, sqrt(x * x + (y - 1.608) ** 2)) * (z > 0.1) + 0.35 * (abs(x) > 0.104));
      paint(shade, part.open[i], ROUGH[part.name]);
    }
    for (const n of part.points) pos.push(n);
    for (const n of part.normals) nor.push(n);
    for (const n of part.uv) uv.push(n);
    for (const n of part.skinIndex) ski.push(n);
    for (const n of part.skinWeight) skw.push(n);
    for (const n of part.index) idx.push(n + from);
  }
  /** Fix something to one bone. */
  const attach = (points, normals, index, bone, color, rough, open) => {
    const from = pos.length / 3, count = points.length / 3;
    for (const n of points) pos.push(n);
    for (const n of normals) nor.push(n);
    for (let i = 0; i < count; i++) {
      uv.push(0, 0);
      ski.push(bone, 0, 0, 0);
      skw.push(1, 0, 0, 0);
      paint(color, open ? open[i] : 1, rough);
    }
    for (const n of index) idx.push(n + from);
  };
  const raise = 1.55 + lift, { points, normals, index, open } = hair(p.hs), raised = points.map((n, i) => (i % 3 === 1 ? n + raise : n));
  attach(raised, normals, index, 1, new T.Color(p.hs === 'cap' ? m.accent : m.hair), p.hs === 'cap' ? 0.9 : 0.62, open);
  if (p.hs === 'cap') {
    // Some hair still shows below the cap.
    const short = hair('short'), keep = [];
    for (let i = 0; i < short.index.length; i += 3) if (short.index.slice(i, i + 3).every((n) => short.points[n * 3 + 1] < 0.135)) keep.push(...short.index.slice(i, i + 3));
    attach(short.points.map((n, i) => (i % 3 === 1 ? n + raise : n)), short.normals, keep, 1, new T.Color(m.hair), 0.62, short.open);
  }
  for (const [geometry, color, rough, matrix] of features(face, m, p)) {
    const g = matrix ? geometry.clone().applyMatrix4(matrix) : geometry;
    attach([...g.attributes.position.array].map((n, i) => (i % 3 === 1 ? n + raise : n)), g.attributes.normal.array, g.index.array, 1, new T.Color(color), rough);
  }
  const g = new T.BufferGeometry();
  g.setAttribute('position', new T.Float32BufferAttribute(pos, 3));
  g.setAttribute('normal', new T.Float32BufferAttribute(nor, 3));
  g.setAttribute('uv', new T.Float32BufferAttribute(uv, 2));
  g.setAttribute('color', new T.Float32BufferAttribute(col, 4));
  g.setAttribute('skinIndex', new T.Uint8BufferAttribute(ski, 4));
  g.setAttribute('skinWeight', new T.Float32BufferAttribute(skw, 4));
  g.setIndex(pos.length / 3 > 65535 ? new T.Uint32BufferAttribute(idx, 1) : new T.Uint16BufferAttribute(idx, 1));
  const mesh = new T.SkinnedMesh(g, material(k));
  mesh.add(bones.body);
  mesh.bind(new T.Skeleton(bones.list));
  mesh.boundingSphere = new T.Sphere(new T.Vector3(0, 0.85, 0), 1.15);
  mesh.castShadow = mesh.receiveShadow = true;
  k.at.add(mesh);
  const rest = { arm: bones.arms[0].rotation.x, fore: bones.fore[0].rotation.x };
  return { mesh, rest, body: bones.body, lift, head: bones.head, arms: bones.arms, fore: bones.fore, legs: bones.legs, knees: bones.knees };
}
