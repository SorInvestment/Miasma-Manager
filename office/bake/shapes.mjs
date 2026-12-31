// Noise and simple shapes, collected into one list of points and triangles.

export const { abs, atan2, cos, exp, floor, hypot, max, min, PI, pow, sign, sin, sqrt } = Math;
export const clamp = (x, a = 0, b = 1) => min(b, max(a, x));
export const mix = (a, b, t) => a + (b - a) * t;
export const smooth = (a, b, x) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); };
export const blend = (a, b, t) => a.map((v, i) => mix(v, b[i], t));
export const times = (a, k) => a.map((v) => v * k);
/** '#rrggbb' as the amounts of light that a screen shows for it. */
export const paint = (hex) => [1, 3, 5].map((i) => { const v = parseInt(hex.slice(i, i + 2), 16) / 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; });

export const random = (seed) => () => {
  seed = (seed + 0x6d2b79f5) | 0;
  let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
};

const corner = (x, y, z) => {
  let h = Math.imul(x, 374761393) ^ Math.imul(y, 668265263) ^ Math.imul(z, 1274126177);
  h = Math.imul(h ^ (h >>> 13), 1103515245);
  return ((h ^ (h >>> 16)) >>> 0) / 2147483648 - 1;
};
/** Soft random bumps between -1 and 1. */
export function noise(x, y = 0, z = 0) {
  const i = floor(x), j = floor(y), k = floor(z), f = x - i, g = y - j, h = z - k;
  const u = f * f * f * (f * (f * 6 - 15) + 10), v = g * g * g * (g * (g * 6 - 15) + 10), w = h * h * h * (h * (h * 6 - 15) + 10);
  const row = (b, c) => mix(corner(i, j + b, k + c), corner(i + 1, j + b, k + c), u);
  return mix(mix(row(0, 0), row(1, 0), v), mix(row(0, 1), row(1, 1), v), w);
}
/** Bumps on bumps on bumps. */
export function rough(x, y, z, layers = 4) {
  let sum = 0, size = 0.5;
  for (let i = 0; i < layers; i++, size /= 2) { sum += noise(x, y, z) * size; x = x * 2.03 + 17; y = y * 2.03 + 5; z = z * 2.03 + 9; }
  return sum;
}

/** What a surface is made of. */
export const SOLID = 0, LEAF = 1, GLOW = 2, WATER = 3, ROOF = 4, WALL = 5;

/** Balls made of triangles. The first has 12 points, and each further one 4 times the triangles. */
const balls = (() => {
  const g = (1 + sqrt(5)) / 2, unit = ([x, y, z]) => { const l = hypot(x, y, z); return [x / l, y / l, z / l]; };
  let points = [[-1, g, 0], [1, g, 0], [-1, -g, 0], [1, -g, 0], [0, -1, g], [0, 1, g], [0, -1, -g], [0, 1, -g], [g, 0, -1], [g, 0, 1], [-g, 0, -1], [-g, 0, 1]].map(unit);
  let faces = [[0, 11, 5], [0, 5, 1], [0, 1, 7], [0, 7, 10], [0, 10, 11], [1, 5, 9], [5, 11, 4], [11, 10, 2], [10, 7, 6], [7, 1, 8], [3, 9, 4], [3, 4, 2], [3, 2, 6], [3, 6, 8], [3, 8, 9], [4, 9, 5], [2, 4, 11], [6, 2, 10], [8, 6, 7], [9, 8, 1]];
  const list = [{ points, faces }];
  for (let n = 0; n < 3; n++) {
    const seen = new Map(), next = [...points], half = (a, b) => {
      const key = a < b ? `${a}/${b}` : `${b}/${a}`;
      if (!seen.has(key)) seen.set(key, next.push(unit(points[a].map((v, i) => v + points[b][i]))) - 1);
      return seen.get(key);
    };
    faces = faces.flatMap(([a, b, c]) => { const ab = half(a, b), bc = half(b, c), ca = half(c, a); return [[a, ab, ca], [b, bc, ab], [c, ca, bc], [ab, bc, ca]]; });
    points = next;
    list.push({ points, faces });
  }
  return list;
})();

export class Shapes {
  constructor() { Object.assign(this, { at: [], facing: [], color: [], kind: [], index: [], parts: [] }); }
  get count() { return this.kind.length; }

  /** Everything added from here on belongs to this part. */
  part(name) { this.parts.push({ name, from: this.index.length / 3 }); }

  point([x, y, z], [nx, ny, nz], [r, g, b], kind = SOLID) {
    this.at.push(x, y, z);
    this.facing.push(nx, ny, nz);
    this.color.push(r, g, b);
    return this.kind.push(kind) - 1;
  }

  /** A flat piece with corners a, b, c, d, seen counterclockwise. color can be a function of the position. */
  quad(a, b, c, d, color, { nu = 1, nv = 1, kind = SOLID } = {}) {
    const u = b.map((v, i) => v - a[i]), v = d.map((w, i) => w - a[i]), n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]], l = hypot(...n) || 1, first = this.count;
    for (let j = 0; j <= nv; j++) for (let i = 0; i <= nu; i++) {
      const p = blend(blend(a, b, i / nu), blend(d, c, i / nu), j / nv);
      this.point(p, n.map((x) => x / l), typeof color === 'function' ? color(p) : color, kind);
    }
    for (let j = 0; j < nv; j++) for (let i = 0; i < nu; i++) { const q = first + j * (nu + 1) + i; this.index.push(q, q + 1, q + nu + 2, q, q + nu + 2, q + nu + 1); }
  }

  /** put moves a point from the box's own space into the world. */
  box(put, [x0, y0, z0], [x1, y1, z1], color, { open = '', kind } = {}) {
    const p = (x, y, z) => put(x, y, z), side = (name, ...corners) => open.includes(name) || this.quad(...corners, color, { kind });
    side('f', p(x0, y0, z1), p(x1, y0, z1), p(x1, y1, z1), p(x0, y1, z1));
    side('b', p(x1, y0, z0), p(x0, y0, z0), p(x0, y1, z0), p(x1, y1, z0));
    side('r', p(x1, y0, z1), p(x1, y0, z0), p(x1, y1, z0), p(x1, y1, z1));
    side('l', p(x0, y0, z0), p(x0, y0, z1), p(x0, y1, z1), p(x0, y1, z0));
    side('t', p(x0, y1, z1), p(x1, y1, z1), p(x1, y1, z0), p(x0, y1, z0));
    side('u', p(x0, y0, z0), p(x1, y0, z0), p(x1, y0, z1), p(x0, y0, z1));
  }

  /** A cushion: a ball pressed into a box. */
  cushion(put, [cx, cy, cz], [rx, ry, rz], color, square = 0.42) {
    const { points, faces } = balls[2], first = this.count, bend = (v, k = square) => sign(v) * abs(v) ** k;
    for (const [x, y, z] of points) {
      const o = put(0, 0, 0), n = put(bend(x, 1.5), bend(y, 1.5), bend(z, 1.5)).map((v, i) => v - o[i]), l = hypot(...n);
      this.point(put(cx + bend(x) * rx, cy + bend(y, 0.6) * ry, cz + bend(z) * rz), n.map((v) => v / l), color);
    }
    for (const f of faces) this.index.push(...f.map((i) => first + i));
  }

  /** A round trunk or post through a list of [x, y, z, radius]. */
  tube(path, color, sides = 5, kind = SOLID) {
    const first = this.count;
    path.forEach(([x, y, z, r]) => { for (let i = 0; i < sides; i++) { const a = (i / sides) * 2 * PI; this.point([x + cos(a) * r, y, z + sin(a) * r], [cos(a), 0, sin(a)], color, kind); } });
    for (let j = 0; j < path.length - 1; j++) for (let i = 0; i < sides; i++) {
      const a = first + j * sides + i, b = first + j * sides + ((i + 1) % sides);
      this.index.push(a, a + sides, b, b, a + sides, b + sides);
    }
  }

  /** A bumpy ball of leaves. shape(up) can make it thinner toward the top. */
  puff([cx, cy, cz], [rx, ry, rz], color, { detail = 1, bumps = 0.34, size = 2.1, shape = () => 1, kind = LEAF, shade = 0.3 } = {}) {
    const { points, faces } = balls[detail], first = this.count, at = [], normal = points.map(() => [0, 0, 0]), lumps = [];
    points.forEach(([x, y, z]) => {
      const lump = noise(x * size + cx * 1.3, y * size + cy * 1.3, z * size + cz * 1.3) + 0.5 * noise(x * size * 2.7 + cx, y * size * 2.7 + 9, z * size * 2.7 + cz), k = 1 + lump * bumps, s = shape(y);
      lumps.push(lump);
      at.push([cx + x * rx * k * s, cy + y * ry * (1 + lump * bumps * 0.4), cz + z * rz * k * s]);
    });
    for (const [a, b, c] of faces) {
      const u = at[b].map((v, i) => v - at[a][i]), v = at[c].map((w, i) => w - at[a][i]), n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]];
      for (const p of [a, b, c]) for (let i = 0; i < 3; i++) normal[p][i] += n[i];
      this.index.push(first + a, first + b, first + c);
    }
    points.forEach(([, y], i) => {
      const n = normal[i], l = hypot(...n) || 1;
      this.point(at[i], n.map((v) => v / l), times(color, 1 + lumps[i] * shade + y * 0.12), kind);
    });
  }

  /** Many small leaves around a ball, so a tree near the window has a real edge. */
  leaves([cx, cy, cz], [rx, ry, rz], color, count, size, r, near = 0.72, corners = 4, { shape = () => 1, low = 1.7, lift = 0 } = {}) {
    for (let i = 0; i < count; i++) {
      const up = 1 - r() * low, a = r() * 2 * PI, s = sqrt(max(0, 1 - up * up)) * shape(up), out = [cos(a) * s, up, sin(a) * s], far = near + r() * (1.14 - near);
      const p = [cx + out[0] * rx * far, cy + out[1] * ry * far, cz + out[2] * rz * far], turn = r() * 2 * PI, w = size * (0.6 + r() * 0.8), l = w * 1.7;
      const right = [cos(turn), (r() - 0.5) * 0.9, sin(turn)], ahead = blend([-sin(turn) * 0.8, (r() - 0.6) * 0.9, cos(turn) * 0.8], [out[0] * 0.5, 1.2, out[2] * 0.5], lift), tint = times(color, 0.75 + r() * 0.6), first = this.count;
      for (const [u, v] of corners === 4 ? [[0, 0], [0.5, 0.45], [0, 1], [-0.5, 0.45]] : [[-0.45, 0.1], [0.45, 0.2], [0, 1]]) this.point(p.map((c, k) => c + right[k] * u * w + ahead[k] * v * l), out, tint, LEAF);
      this.index.push(first, first + 1, first + 2);
      if (corners === 4) this.index.push(first, first + 2, first + 3);
    }
  }
}
