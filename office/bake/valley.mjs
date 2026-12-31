// The valley outside the window: a garden, a river, and a small town on the hill across it.
// x goes right, y goes up, and -z goes away from the office. The terrace ends at z = -13.4.
import { GLOW, LEAF, PI, ROOF, SOLID, Shapes, WALL, WATER, abs, blend, clamp, cos, exp, floor, hypot, max, min, mix, noise, paint, random, rough, sign, sin, smooth, sqrt, times } from './shapes.mjs';

export const EDGE = -13.6, RIVER = -5.2;
const QUAY = -3.9;
export const nearBank = (x) => -44 + 4 * noise(x * 0.03, 3.1) - 0.0012 * x * x;
export const farBank = (x) => -112 - 5 * noise(x * 0.02, 8.2) - 0.0022 * x * x;

/** The height of the ground. */
export function land(x, z) {
  const near = nearBank(x), far = farBank(x);
  if (z > near) {
    const t = clamp((z - near) / (EDGE - near));
    return mix(RIVER - 0.5, -1.4, t ** 0.75) + rough(x * 0.09, z * 0.09, 1, 3) * 0.9 * smooth(0, 0.25, t) * smooth(1, 0.8, t);
  }
  if (z > far) return RIVER - 1.6;
  const d = far - z, hill = smooth(60, 190, d);
  return QUAY + 14 * (1 - exp(-max(0, d - 5) / 60)) + 0.02 * d + hill * (rough(x * 0.011, z * 0.011, 4, 4) * 15 + 6 * smooth(-20, -140, x) - 5 * smooth(40, 140, x));
}

const WALLS = ['#e8d3ae', '#dcb98a', '#eadfc9', '#d9a57c', '#cf9470', '#e6c79c', '#f0e6d4', '#cdb48c', '#dfae8e'].map(paint);
const ROOFS = ['#a9573a', '#b5643f', '#96492f', '#bd7048', '#a35d42'].map(paint);
const SHUTTERS = ['#4f6b52', '#6b4a35', '#54707a', '#7d3f2f', '#8a8f6a'].map(paint);
const STONE = paint('#b9a68a'), PALE = paint('#e9dfcb'), DARK = paint('#2a2622'), IRON = paint('#2b2825'), WOOD = paint('#6b4a30'), LIGHT = [2.6, 1.55, 0.62];

/** Turn a shape's own space into the world: moved to x, y, z and turned by yaw. */
const placed = (x, y, z, yaw) => { const c = cos(yaw), s = sin(yaw); return (a, b, d) => [x + a * c + d * s, y + b, z - a * s + d * c]; };

function windowOn(s, r, spot, wide, tall, shutter, lit) {
  // spot(across, up, out) is a point on the wall.
  const plate = (w0, w1, h0, h1, out, color, kind) => s.quad(spot(w0, h0, out), spot(w1, h0, out), spot(w1, h1, out), spot(w0, h1, out), color, { kind });
  const w = wide / 2;
  plate(-w - 0.13, w + 0.13, -0.13, tall + 0.13, 0.03, PALE);
  plate(-w, w, 0, tall, 0.05, lit ? times(LIGHT, 0.5 + r() * 0.6) : times([0.05, 0.06, 0.07], 0.6 + r()), lit ? GLOW : SOLID);
  plate(-w - 0.2, w + 0.2, -0.2, -0.08, 0.16, PALE);
  if (!shutter) return;
  plate(-w - 0.56, -w - 0.06, -0.04, tall + 0.04, 0.1, shutter);
  plate(w + 0.06, w + 0.56, -0.04, tall + 0.04, 0.1, shutter);
}

function house(s, r, { x, z, yaw, w, d, floors, wall = WALLS[floor(r() * WALLS.length)], roof = ROOFS[floor(r() * ROOFS.length)], across = r() < 0.6, shop = false, plain = false }) {
  const corners = [[-w, -d], [w, -d], [-w, d], [w, d]].map(([a, b]) => { const [px, , pz] = placed(x, 0, z, yaw)(a / 2, 0, b / 2); return land(px, pz); });
  const low = min(...corners) - 0.8, start = max(land(x, z), corners[2], corners[3]) - low, tall = start + floors * 2.9 + 0.5, put = placed(x, low, z, yaw);
  const shutter = SHUTTERS[floor(r() * SHUTTERS.length)], aged = (p) => times(wall, 0.9 + 0.2 * noise(p[0] * 0.9, p[1] * 0.7, p[2] * 0.9) - 0.16 * smooth(2.2, 0, p[1] - low - start)), cut = { nu: 3, nv: floors + 1, kind: WALL };
  s.quad(put(-w / 2, 0, d / 2), put(w / 2, 0, d / 2), put(w / 2, tall, d / 2), put(-w / 2, tall, d / 2), aged, cut);
  s.quad(put(w / 2, 0, d / 2), put(w / 2, 0, -d / 2), put(w / 2, tall, -d / 2), put(w / 2, tall, d / 2), aged, cut);
  s.quad(put(-w / 2, 0, -d / 2), put(-w / 2, 0, d / 2), put(-w / 2, tall, d / 2), put(-w / 2, tall, -d / 2), aged, cut);
  s.quad(put(w / 2, 0, -d / 2), put(-w / 2, 0, -d / 2), put(-w / 2, tall, -d / 2), put(w / 2, tall, -d / 2), aged, { kind: WALL });
  // The roof's ridge runs along the front or away from it.
  const half = (across ? d : w) / 2, long = (across ? w : d) / 2, rise = half * (0.42 + r() * 0.12), over = 0.45, spot = across ? (a, b, c) => put(a, b, c) : (a, b, c) => put(-c, b, a);
  const tiles = (p) => times(roof, 0.86 + 0.3 * noise(p[0] * 1.7, p[1] * 1.7, p[2] * 1.7) + 0.1 * noise(p[0] * 0.4, 3, p[2] * 0.4)), drop = (over * rise) / half;
  for (const q of [1, -1]) {
    const eave = (a, dy = 0) => spot(a, tall - drop + dy, q * (half + over)), ridge = (a) => spot(a, tall + rise, 0), e = (long + 0.35) * q;
    s.quad(eave(-e), eave(e), ridge(e), ridge(-e), tiles, { nu: 5, nv: 3, kind: ROOF });
    s.quad(eave(-e, -0.2), eave(e, -0.2), eave(e), eave(-e), times(roof, 0.6));
    const n = spot(1, 0, 0).map((v, i) => v - spot(0, 0, 0)[i]), at = [spot(q * long, tall, half * q), spot(q * long, tall, -half * q), spot(q * long, tall + rise, 0)].map((p) => s.point(p, n.map((v) => v * q), aged(p), WALL));
    s.index.push(...at);
    // The edge of the roof on that side
    s.quad(spot(e, tall - drop - 0.2, half + over), spot(e, tall - drop, half + over), spot(e, tall + rise, 0), spot(e, tall + rise - 0.22, 0), times(roof, 0.7));
    s.quad(spot(e, tall + rise - 0.22, 0), spot(e, tall + rise, 0), spot(e, tall - drop, -half - over), spot(e, tall - drop - 0.2, -half - over), times(roof, 0.7));
  }
  if (r() < 0.85) {
    const a = (r() - 0.5) * long, c = (r() < 0.5 ? 1 : -1) * half * 0.35, base = tall + rise * 0.6;
    const stack = (p, q, h) => spot(a + p, base + h, c + q);
    s.box((p, h, q) => stack(p, q, h), [-0.35, -0.6, -0.3], [0.35, rise * 0.4 + 0.9, 0.3], times(wall, 0.85), { open: 'u' });
    s.box((p, h, q) => stack(p, q, h), [-0.45, rise * 0.4 + 0.9, -0.4], [0.45, rise * 0.4 + 1.05, 0.4], times(roof, 0.8));
  }
  if (plain) return;
  const front = (a, b, c) => put(a, b, d / 2 + c), sides = [[(a, b, c) => put(w / 2 + c, b, -a), d], [(a, b, c) => put(-w / 2 - c, b, a), d]];
  const n = max(2, floor(w / 2.3)), step = w / n;
  for (let f = 0; f < floors; f++) for (let i = 0; i < n; i++) {
    const a = (i - (n - 1) / 2) * step, up = start + f * 2.9 + 0.95;
    if (f === 0 && i === floor(n / 2)) {
      s.quad(front(a - 0.75, start - 0.6, 0.04), front(a + 0.75, start - 0.6, 0.04), front(a + 0.75, start + 2.45, 0.04), front(a - 0.75, start + 2.45, 0.04), PALE);
      s.quad(front(a - 0.55, start - 0.6, 0.08), front(a + 0.55, start - 0.6, 0.08), front(a + 0.55, start + 2.25, 0.08), front(a - 0.55, start + 2.25, 0.08), times(shutter, 0.8));
    } else if (f === 0 && shop) {
      s.quad(front(a - 0.95, start + 0.1, 0.05), front(a + 0.95, start + 0.1, 0.05), front(a + 0.95, start + 2.2, 0.05), front(a - 0.95, start + 2.2, 0.05), times(LIGHT, 0.4 + r() * 0.4), { kind: GLOW });
      const cloth = [paint('#b5492a'), paint('#d8a13c'), paint('#e9dfcb'), paint('#3e6663')][floor(r() * 4)];
      s.quad(front(a - 1.1, start + 2.15, 1.5), front(a + 1.1, start + 2.15, 1.5), front(a + 1.1, start + 2.75, 0.05), front(a - 1.1, start + 2.75, 0.05), cloth);
      s.quad(front(a - 1.1, start + 1.9, 1.5), front(a + 1.1, start + 1.9, 1.5), front(a + 1.1, start + 2.15, 1.5), front(a - 1.1, start + 2.15, 1.5), times(cloth, 0.8));
    } else windowOn(s, r, (u, v, o) => front(a + u, up + v, o), 0.95, f === floors - 1 && floors > 2 ? 1.1 : 1.45, r() < 0.8 && shutter, r() < 0.22);
  }
  for (const [spotOn, width] of sides) {
    const m = max(1, floor(width / 3));
    for (let f = 0; f < floors; f++) for (let i = 0; i < m; i++) if (r() < 0.75) windowOn(s, r, (u, v, o) => spotOn((i - (m - 1) / 2) * (width / m) + u, start + f * 2.9 + 0.95 + v, o), 0.9, 1.35, r() < 0.6 && shutter, r() < 0.16);
  }
  if (floors > 1 && r() < 0.35) {
    // A balcony with flower boxes
    const a = (floor(r() * n) - (n - 1) / 2) * step, up = start + 2.9 + 0.75;
    s.box(front, [a - 1.2, up - 0.15, 0], [a + 1.2, up, 1], STONE);
    s.box(front, [a - 1.2, up, 0.92], [a + 1.2, up + 0.85, 0.98], IRON);
    s.puff(front(a, up + 0.9, 0.95), [1.1, 0.25, 0.22], r() < 0.5 ? paint('#a63a3a') : paint('#6d7a3f'), { detail: 0 });
  }
}

/* ---------- trees ---------- */

const GREENS = { oak: '#56602f', olive: '#6f7550', cypress: '#2f3f2a', pine: '#43552d', poplar: '#6b7038', gold: '#a0752c' };
const green = (r, name) => { const c = paint(GREENS[name]), k = 0.8 + r() * 0.45, t = r() * 0.12; return [c[0] * k * (1 + t), c[1] * k, c[2] * k * (1 - t)]; };
const trunk = (s, x, y, z, h, w, lean = 0) => s.tube([[x, y - 0.5, z, w * 1.3], [x + lean * 0.4, y + h * 0.5, z, w], [x + lean, y + h, z, w * 0.7]], paint('#5c4632'));

/** leaf: the size of single leaves around the crown, or 0 for a tree too far away to show any. */
export function tree(s, r, kind, x, z, size = 1, detail = 1, y = land(x, z), leaf = 0) {
  const color = green(r, kind), core = leaf ? 0.84 : 1, inner = times(color, leaf ? 0.75 : 1);
  const leaves = (at, reach, tint = color) => { if (leaf) s.leaves(at, reach, tint, floor((5.5 * reach[0] * (reach[0] + reach[1])) / (leaf * leaf)), leaf, r, 0.8, 3); };
  if (kind === 'cypress') {
    // A narrow flame. Close to the window, its branches point up.
    const at = [x, y + 3.9 * size, z], reach = [0.85 * size, 4.3 * size, 0.85 * size], shape = (up) => sqrt(clamp(0.62 - up * 0.6, 0.02, 1));
    if (leaf) s.leaves(at, reach, color, floor((34 * size * size) / (leaf * leaf)), leaf, r, 0.8, 3, { shape, low: 1.97, lift: 0.85 });
    return s.puff(at, [reach[0] * core, reach[1], reach[2] * core], inner, { detail: detail + 1, bumps: leaf ? 0.16 : 0.3, size: 2.6, shape });
  }
  if (kind === 'poplar') return trunk(s, x, y, z, 3 * size, 0.18 * size), leaves([x, y + 5.6 * size, z], [1.25 * size, 4 * size, 1.25 * size]), s.puff([x, y + 5.6 * size, z], [1.35 * size * core, 4.4 * size * core, 1.35 * size * core], inner, { detail: detail + 1, bumps: 0.35, size: 2.2, shape: (up) => sqrt(clamp(0.85 - up * 0.4, 0.1, 1)) });
  const flat = kind === 'pine', h = (flat ? 6 : 2.4) * size, lean = (r() - 0.5) * size, n = detail ? (flat ? 5 : 4) : 2, wide = (flat ? 2.7 : 1.7) * size;
  trunk(s, x, y, z, h + (flat ? 0.6 : 0.4) * size, (flat ? 0.24 : 0.2) * size, lean);
  for (let i = 0; i < n; i++) {
    const a = i * 2.4 + r() * 2, out = i ? wide * (0.55 + r() * 0.25) : 0, w = wide * (i ? 0.55 + r() * 0.25 : 0.85);
    const at = [x + lean + cos(a) * out, y + h + (flat ? 0.5 + r() * 0.5 : 0.9 + r() * 1.1) * size, z + sin(a) * out], reach = [w, w * (flat ? 0.42 : 0.8), w], tint = times(color, 0.9 + r() * 0.2);
    s.puff(at, times(reach, core), leaf ? times(tint, 0.75) : tint, { detail });
    leaves(at, reach, tint);
  }
}

/** A tree close to the window: branches with single leaves, so sunlight falls through it. */
export function leafyTree(s, r, { x, z, y = land(x, z), height, wide, leaves, color, size, lean = 0 }) {
  const bark = paint('#5c4632'), top = [x + lean, y + height, z], thick = wide / 12, clump = wide * 0.37;
  s.tube([[x, y - height * 0.06, z, thick], [x + lean * 0.25, y + height * 0.4, z, thick * 0.73], [x + lean * 0.7, y + height * 0.75, z, thick * 0.53], [...top, thick * 0.33]], bark, 7);
  const count = 11;
  for (let i = 0; i < count; i++) {
    const a = i * 2.4 + r(), out = wide * (0.35 + 0.6 * sqrt((i + 0.5) / count)), from = 0.62 + r() * 0.3, end = [top[0] + cos(a) * out, top[1] + (r() - 0.35) * clump, top[2] + sin(a) * out];
    const root = [x + lean * from, y + height * from, z];
    s.tube([[...root, thick * 0.3], [...blend(root, end, 0.55).map((v, k) => v + (k === 1 ? wide * 0.1 : 0)), thick * 0.2], [...end, thick * 0.1]], bark, 4);
    s.leaves(end, [clump, clump * 0.52, clump], color, leaves, size, r, 0.3);
    s.leaves(blend(root, end, 0.6), [clump * 0.73, clump * 0.4, clump * 0.73], times(color, 0.85), floor(leaves * 0.5), size, r, 0.3);
  }
}

/* ---------- ground, river, and roads ---------- */

/** The color of the ground: streets in town, and a patchwork of fields on the hills. */
export function groundColor(x, z) {
  const n = rough(x * 0.13, z * 0.13, 2, 4), grass = blend(paint('#6a6d3a'), paint('#9c8650'), clamp(0.45 + n));
  if (z > farBank(x)) return grass;
  const d = farBank(x) - z, i = floor(x / 26 + noise(x * 0.02, z * 0.02) * 0.9), j = floor(z / 21 + noise(x * 0.02, z * 0.02, 5) * 0.9), pick = noise(i * 3.7, j * 5.3, 1);
  const field = [paint('#7d7d42'), paint('#b3935a'), paint('#69713e'), paint('#98804c'), paint('#bf9f63')][floor(clamp(pick * 1.6 + 0.5, 0, 0.99) * 5)];
  const town = smooth(62, 38, hypot(x + 4, (z + 102) * 1.25)), c = blend(field, grass, 0.35), rows = 1 + 0.16 * sin((x * cos(j) + z * sin(j)) * 1.6) * smooth(60, 100, d);
  return blend(times(c, rows * (0.9 + n * 0.3)), paint('#c7b28d'), town * 0.75);
}

function ground(s) {
  const sheet = (xs, ts, spot) => {
    const first = s.count;
    for (const t of ts) for (const x of xs) {
      const z = spot(x, t), y = land(x, z), e = 0.6, nx = land(x - e, z) - land(x + e, z), nz = land(x, z - e) - land(x, z + e), l = hypot(nx, 2 * e, nz);
      s.point([x, y, z], [nx / l, (2 * e) / l, nz / l], groundColor(x, z));
    }
    for (let j = 0; j < ts.length - 1; j++) for (let i = 0; i < xs.length - 1; i++) { const a = first + j * xs.length + i, b = a + xs.length; s.index.push(a, a + 1, b, a + 1, b + 1, b); }
  };
  const spread = (n, reach, power) => Array.from({ length: n * 2 + 1 }, (_, i) => { const t = (i - n) / n; return sign(t) * abs(t) ** power * reach; });
  s.part('garden');
  sheet(spread(30, 95, 1.35), Array.from({ length: 14 }, (_, i) => i / 13), (x, t) => mix(EDGE + 0.4, nearBank(x) - 0.4, t));
  s.part('land');
  sheet(spread(62, 420, 1.9), Array.from({ length: 64 }, (_, i) => 0.05 + (i / 63) ** 1.75 * 350), (x, d) => farBank(x) - d);
  // The river lies between the banks. Its color comes from what it mirrors.
  s.part('river');
  const xs = spread(40, 170, 1.25), first = s.count, across = 12;
  for (let j = 0; j <= across; j++) for (const x of xs) s.point([x, RIVER, mix(nearBank(x) + 0.6, farBank(x) - 0.1, j / across)], [0, 1, 0], [0.02, 0.045, 0.04], WATER);
  for (let j = 0; j < across; j++) for (let i = 0; i < xs.length - 1; i++) { const a = first + j * xs.length + i, b = a + xs.length; s.index.push(a, a + 1, b, a + 1, b + 1, b); }
  // The stone quay along the town
  s.part('town');
  for (let x = -120; x < 116; x += 2) {
    const a = farBank(x), b = farBank(x + 2), stone = (p) => times(STONE, 0.8 + 0.35 * noise(p[0] * 1.9, p[1] * 2.3, 1));
    s.quad([x, RIVER - 0.4, a + 0.05], [x + 2, RIVER - 0.4, b + 0.05], [x + 2, QUAY + 0.25, b + 0.05], [x, QUAY + 0.25, a + 0.05], stone, { nv: 2, kind: WALL });
    s.quad([x, QUAY + 0.25, a + 0.05], [x + 2, QUAY + 0.25, b + 0.05], [x + 2, QUAY + 0.25, b - 0.5], [x, QUAY + 0.25, a - 0.5], PALE);
  }
}

function bridge(s, x) {
  const from = nearBank(x) + 2.5, to = farBank(x) - 1.5, long = from - to, steps = 100, wide = 1.7, arches = 5;
  const deck = (t) => mix(land(x, from) + 0.3, QUAY + 0.6, t) + sin(t * PI) * 2.2, under = (t) => {
    const u = ((t * arches) % 1) * 2 - 1, k = abs(u) / 0.8;
    return k >= 1 ? RIVER - 1 : min(RIVER + 0.2 + sqrt(1 - k * k) * 3.1, deck(t) - 0.55);
  };
  const stone = (p) => times(STONE, 0.85 + 0.35 * noise(p[0] * 2, p[1] * 2.4, p[2] * 2));
  for (let i = 0; i < steps; i++) {
    const a = i / steps, b = (i + 1) / steps, za = from - a * long, zb = from - b * long;
    for (const side of [1, -1]) {
      const w = x + wide * side, face = [[w, under(a), za], [w, under(b), zb], [w, deck(b) + 0.75, zb], [w, deck(a) + 0.75, za]], inner = w - 0.3 * side;
      s.quad(...(side > 0 ? face : [face[1], face[0], face[3], face[2]]), stone, { nv: 3, kind: WALL });
      const cap = [[w, deck(a) + 0.75, za], [w, deck(b) + 0.75, zb], [inner, deck(b) + 0.75, zb], [inner, deck(a) + 0.75, za]];
      s.quad(...(side > 0 ? cap : [cap[1], cap[0], cap[3], cap[2]]), PALE);
    }
    s.quad([x - wide, deck(a), za], [x + wide, deck(a), za], [x + wide, deck(b), zb], [x - wide, deck(b), zb], paint('#c7b28d'));
    s.quad([x - wide, under(b), zb], [x + wide, under(b), zb], [x + wide, under(a), za], [x - wide, under(a), za], stone);
  }
}

function church(s, r, x, z, yaw) {
  const wall = paint('#e6d3b3'), y = land(x, z) - 0.6, put = placed(x, y, z, yaw);
  house(s, r, { x, z, yaw, w: 9.5, d: 17, floors: 3, wall, across: false, plain: true });
  const front = (a, b, c) => put(a, b, 8.5 + c), rose = (radius, out, color, kind) => { for (let i = 0; i < 12; i++) { const a = (i / 12) * 2 * PI, b = ((i + 1) / 12) * 2 * PI, first = s.count, n = front(0, 0, 1).map((v, k) => v - front(0, 0, 0)[k]); for (const p of [[0, 0], [cos(a), sin(a)], [cos(b), sin(b)]]) s.point(front(p[0] * radius, 8.1 + p[1] * radius, out), n, color, kind); s.index.push(first, first + 1, first + 2); } };
  rose(1.35, 0.06, PALE);
  rose(1, 0.1, times(LIGHT, 0.6), GLOW);
  s.quad(front(-1.3, 0, 0.06), front(1.3, 0, 0.06), front(1.3, 4.2, 0.06), front(-1.3, 4.2, 0.06), PALE);
  s.quad(front(-1, 0, 0.1), front(1, 0, 0.1), front(1, 3.8, 0.1), front(-1, 3.8, 0.1), WOOD);
  const tower = placed(...put(-7.4, 0, 3.5), yaw), w = 2.2, tall = 17.4, aged = (p) => times(wall, 0.88 + 0.26 * noise(p[0], p[1] * 0.8, p[2]));
  const ring = (h0, h1, k, color, cut) => [[1, 1, -1, 1], [1, -1, 1, 1], [-1, -1, 1, -1], [-1, 1, -1, -1]].forEach(([ax, az, bx, bz]) => s.quad(tower(bx * k, h0, bz * k), tower(ax * k, h0, az * k), tower(ax * k, h1, az * k), tower(bx * k, h1, bz * k), color, cut));
  ring(-1, tall, w, aged, { nu: 2, nv: 12, kind: WALL });
  for (const h of [5.9, 11.6, tall]) { ring(h - 0.25, h + 0.1, w + 0.22, PALE); s.quad(tower(-w - 0.22, h + 0.1, w + 0.22), tower(w + 0.22, h + 0.1, w + 0.22), tower(w + 0.22, h + 0.1, -w - 0.22), tower(-w - 0.22, h + 0.1, -w - 0.22), PALE); }
  for (const turn of [0, PI / 2, -PI / 2]) {
    const face = placed(...tower(0, 0, 0), yaw + turn), on = (a, b, c) => face(a, b, w + c);
    for (const a of [-0.85, 0.85]) s.quad(on(a - 0.5, 12.8, 0.05), on(a + 0.5, 12.8, 0.05), on(a + 0.5, 15.9, 0.05), on(a - 0.5, 15.9, 0.05), DARK);
    s.quad(on(-0.35, 7.6, 0.05), on(0.35, 7.6, 0.05), on(0.35, 9.5, 0.05), on(-0.35, 9.5, 0.05), DARK);
  }
  const roof = paint('#a9573a'), tip = tower(0, tall + 5.2, 0);
  for (const [ax, az, bx, bz] of [[-1, 1, 1, 1], [1, 1, 1, -1], [1, -1, -1, -1], [-1, -1, -1, 1]]) s.quad(tower(ax * (w + 0.3), tall + 0.1, az * (w + 0.3)), tower(bx * (w + 0.3), tall + 0.1, bz * (w + 0.3)), tip, tip, roof, { nu: 2, nv: 3, kind: ROOF });
  s.box(tower, [-0.06, tall + 5, -0.06], [0.06, tall + 6.7, 0.06], IRON);
  s.box(tower, [-0.45, tall + 6, -0.06], [0.45, tall + 6.12, 0.06], IRON);
}

function boat(s, r, x, z, yaw) {
  const put = placed(x, RIVER, z, yaw), long = 2.1 + r() * 1.2, wide = 0.75, color = [paint('#e9e2d2'), paint('#2f5a6b'), paint('#a8452a'), paint('#d8a13c')][floor(r() * 4)], n = 8;
  const width = (t) => wide * sqrt(max(0, 1 - (abs(t) ** 2.6))), rim = (t) => 0.55 + 0.28 * t * t;
  for (let i = 0; i < n; i++) {
    const a = (i / n) * 2 - 1, b = ((i + 1) / n) * 2 - 1;
    s.quad(put(a * long, -0.1, width(a) * 0.6), put(b * long, -0.1, width(b) * 0.6), put(b * long, rim(b), width(b)), put(a * long, rim(a), width(a)), color);
    s.quad(put(b * long, -0.1, -width(b) * 0.6), put(a * long, -0.1, -width(a) * 0.6), put(a * long, rim(a), -width(a)), put(b * long, rim(b), -width(b)), color);
    s.quad(put(a * long, 0.22, width(a) * 0.9), put(b * long, 0.22, width(b) * 0.9), put(b * long, 0.22, -width(b) * 0.9), put(a * long, 0.22, -width(a) * 0.9), WOOD);
  }
  if (r() < 0.6) {
    const [mx, my, mz] = put(0.2, 0.2, 0);
    s.tube([[mx, my, mz, 0.06], [mx, my + 4.6, mz, 0.03]], WOOD, 4);
    s.box(put, [-long * 0.7, 1.1, -0.09], [0.2, 1.32, 0.09], paint('#efe6d6'));
  }
}

/* ---------- the terrace ---------- */

const SLATE = paint('#3a3633'), BRONZE = paint('#7a5a36'), TEAK = paint('#86664a'), LINEN = paint('#d9cdb8'), CLAY = paint('#a65f3f');

function planter(s, r, x0, x1, z, plants) {
  const put = (a, b, c) => [a, b, c], high = 0.55, w = 0.26;
  s.box(put, [x0, 0, z - w], [x1, high, z + w], SLATE, { open: 'ut' });
  s.quad([x0, high - 0.05, z + w], [x1, high - 0.05, z + w], [x1, high - 0.05, z - w], [x0, high - 0.05, z - w], paint('#3a2a1e'));
  for (const [a, b] of [[z - w, z - w + 0.03], [z + w - 0.03, z + w]]) s.box(put, [x0, high - 0.05, a], [x1, high, b], SLATE, { open: 'u' });
  for (let x = x0 + 0.15; x < x1 - 0.1; x += plants === 'grass' ? 0.2 : 0.3) {
    if (plants === 'grass') {
      // Tall grass: thin blades that lean outward
      const tint = blend(paint('#8c8a4e'), paint('#c2a468'), r());
      for (let i = 0; i < 16; i++) {
        const a = r() * 2 * PI, h = 0.5 + r() * 0.5, lean = 0.12 + r() * 0.25, px = x + (r() - 0.5) * 0.16, pz = z + (r() - 0.5) * 0.24, w2 = 0.008, side = [sin(a) * w2, -cos(a) * w2], n = [cos(a) * 0.4, 0.9, sin(a) * 0.4], first = s.count;
        [[0, 1], [0.55, 0.8], [1, 0.1]].forEach(([t, k]) => { const bx = px + cos(a) * lean * t * t, bz = pz + sin(a) * lean * t * t, y = high - 0.05 + h * (t - 0.18 * t * t); s.point([bx - side[0] * k, y, bz - side[1] * k], n, times(tint, 0.6 + 0.6 * t), LEAF); s.point([bx + side[0] * k, y, bz + side[1] * k], n, times(tint, 0.6 + 0.6 * t), LEAF); });
        s.index.push(first, first + 1, first + 3, first, first + 3, first + 2, first + 2, first + 3, first + 5, first + 2, first + 5, first + 4);
      }
    } else {
      s.puff([x, high + 0.08, z], [0.18, 0.15, 0.18], times(green(r, 'olive'), 0.7), { detail: 1, bumps: 0.35, size: 3 });
      s.leaves([x, high + 0.13, z], [0.22, 0.2, 0.22], green(r, 'olive'), 70, 0.045, r, 0.75);
      for (let i = 0; i < 9; i++) { const a = r() * 6.3, q = 0.05 + r() * 0.14, px = x + cos(a) * q, pz = z + sin(a) * q, y = high + 0.24 + r() * 0.14; s.puff([px, y, pz], [0.018, 0.055, 0.018], blend(paint('#8069a5'), paint('#a493b8'), r()), { detail: 0, bumps: 0 }); }
    }
  }
}

function lounger(s, x, z, yaw) {
  const put = placed(x, 0, z, yaw), leg = (a, c) => s.box(put, [a - 0.03, 0, c - 0.03], [a + 0.03, 0.3, c + 0.03], TEAK, { open: 'ut' });
  for (const a of [-0.36, 0.36]) for (const c of [-0.36, 0.36]) leg(a, c);
  s.box(put, [-0.42, 0.26, -0.42], [0.42, 0.32, 0.42], TEAK);
  for (const a of [-0.42, 0.36]) s.box(put, [a, 0.32, -0.42], [a + 0.06, 0.62, 0.42], TEAK, { open: 'u' });
  const back = (a, b, c) => put(a, 0.3 + b * 0.94 - c * 0.3, -0.36 + c * 0.94 - b * 0.34);
  s.box(back, [-0.36, 0, -0.04], [0.36, 0.62, 0], TEAK);
  s.cushion(put, [0, 0.4, 0.03], [0.35, 0.09, 0.38], LINEN);
  s.cushion(back, [0, 0.36, 0.08], [0.34, 0.3, 0.08], LINEN);
  s.cushion(back, [0.06, 0.24, 0.2], [0.19, 0.16, 0.06], CLAY, 0.6);
}

/** Between the glass (z = -8) and the garden */
function terrace(s, r) {
  const put = (a, b, c) => [a, b, c], end = -13.35;
  // A glass railing: only its posts and the handrail show
  for (let x = -18.75; x <= 18.76; x += 2.5) s.box(put, [x - 0.02, 0, end - 0.02], [x + 0.02, 1.04, end + 0.02], BRONZE, { open: 'ut' });
  s.box(put, [-19, 1.04, end - 0.035], [19, 1.08, end + 0.035], BRONZE);
  s.box(put, [-19, 0.04, end - 0.012], [19, 0.07, end + 0.012], BRONZE);
  planter(s, r, -9.6, -6.2, -12.75, 'lavender');
  planter(s, r, 5.6, 8.4, -12.75, 'grass');
  planter(s, r, -17.5, -11.2, -12.6, 'grass');
  planter(s, r, 11.4, 17.5, -12.6, 'lavender');
  lounger(s, -7.6, -10.6, 2.5);
  lounger(s, -5.7, -10.75, 3.55);
  // A round table with a lantern between the chairs
  s.tube([[-6.65, 0, -10.05, 0.17], [-6.65, 0.03, -10.05, 0.17], [-6.65, 0.05, -10.05, 0.03], [-6.65, 0.42, -10.05, 0.03]], BRONZE, 12);
  s.tube([[-6.65, 0.42, -10.05, 0.02], [-6.65, 0.42, -10.05, 0.33], [-6.65, 0.45, -10.05, 0.33], [-6.65, 0.45, -10.05, 0.01]], TEAK, 20);
  for (const [a, c] of [[-0.06, -0.06], [0.06, -0.06], [-0.06, 0.06], [0.06, 0.06]]) s.box(put, [-6.65 + a - 0.006, 0.45, -10.05 + c - 0.006], [-6.65 + a + 0.006, 0.68, -10.05 + c + 0.006], IRON, { open: 'ut' });
  s.box(put, [-6.72, 0.68, -10.12], [-6.58, 0.71, -9.98], IRON);
  s.box(put, [-6.72, 0.45, -10.12], [-6.58, 0.47, -9.98], IRON);
  s.puff([-6.65, 0.55, -10.05], [0.03, 0.05, 0.03], times(LIGHT, 1.6), { kind: GLOW, bumps: 0, shade: 0, detail: 1 });
  // A long table with benches, and two big pots with small trees
  s.box(put, [5.1, 0.7, -10.9], [7.9, 0.75, -10.05], TEAK);
  for (const x of [5.4, 7.55]) s.box(put, [x, 0, -10.75], [x + 0.06, 0.7, -10.2], TEAK, { open: 'ut' });
  for (const z of [-11.45, -9.75]) { s.box(put, [5.2, 0.42, z], [7.8, 0.46, z + 0.3], TEAK); for (const x of [5.5, 7.45]) s.box(put, [x, 0, z + 0.04], [x + 0.05, 0.42, z + 0.26], TEAK, { open: 'ut' }); }
  for (const [x, z, size] of [[-10.9, -9.6, 0.55], [9.7, -11.4, 0.5], [-3.6, -12.3, 0.4], [4, -12.4, 0.4]]) {
    s.tube([[x, 0, z, 0.4], [x, 1, z, 0.62], [x, 1.1, z, 0.68], [x, 1.2, z, 0.68], [x, 1.2, z, 0.58], [x, 1.04, z, 0.02]].map(([a, b, c, w]) => [a, b * size, c, w * size]), CLAY, 18);
    leafyTree(s, r, { x, z, y: size, height: 3 * size, wide: 1.3 * size, leaves: 85, size: 0.05, lean: 0.1, color: green(r, 'olive') });
  }
  // Bulbs on a wire between thin poles
  const poles = [-17, -10.4, -3.8, 3.4, 10.2, 17];
  for (const x of poles) s.tube([[x, 0, end + 0.12, 0.022], [x, 3.15, end + 0.12, 0.018]], IRON, 6);
  for (let i = 0; i < poles.length - 1; i++) {
    const a = poles[i], b = poles[i + 1], n = 24, hang = (t) => 3.12 - 0.42 * (1 - (2 * t - 1) ** 2);
    for (let k = 0; k < n; k++) { const t0 = k / n, t1 = (k + 1) / n, x0 = mix(a, b, t0), x1 = mix(a, b, t1), z = end + 0.12; s.quad([x0, hang(t0) - 0.006, z], [x1, hang(t1) - 0.006, z], [x1, hang(t1) + 0.006, z], [x0, hang(t0) + 0.006, z], IRON); }
    for (let k = 1; k < 10; k++) { const t = k / 10; s.puff([mix(a, b, t), hang(t) - 0.07, end + 0.12], [0.032, 0.045, 0.032], times(LIGHT, 1.7), { kind: GLOW, bumps: 0, shade: 0, detail: 1 }); }
  }
}

/* ---------- putting it together ---------- */

export function valley() {
  const s = new Shapes(), r = random(11), taken = [];
  const clear = (list, x, z, room) => list.every(([a, b, size]) => hypot(a - x, b - z) > size + room), free = (x, z, room) => clear(taken, x, z, room), take = (x, z, room) => taken.push([x, z, room]);
  ground(s);
  const crossing = 31;
  bridge(s, crossing);
  take(crossing, farBank(crossing) - 3, 5);
  const square = [-17, farBank(-17) - 27];
  church(s, r, ...square, 0.32);
  take(...square, 12);
  take(square[0] + 5, square[1] + 13, 6);
  // Streets follow the river. Houses thin out toward the edge of town.
  const landmarks = [...taken];
  [6.5, 17.5, 28.5, 39.5, 51, 63, 76].forEach((d, row) => {
    for (let x = -66 + r() * 5 + row * 3; x < 62 - row * 4; ) {
      const w = 5.5 + r() * 4, at = x + w / 2, z = farBank(at) - d - r() * (row ? 2 : 0.8), yaw = (farBank(at + 2) - farBank(at - 2)) / -4 + (r() - 0.5) * (row ? 0.3 : 0.08), keep = exp(-(((at + 4) / (52 - row * 3.5)) ** 6));
      if (r() < keep * (row ? 0.9 : 1) && clear(landmarks, at, z, 3.4)) {
        house(s, r, { x: at, z, yaw, w, d: 6 + r() * 2.2, floors: row === 0 ? 2 + floor(r() * 2.4) : 2 + floor(r() * 1.6), shop: row === 0 && r() < 0.65 });
        take(at, z, 3.8);
      }
      x += w + (row ? 0.5 + r() * 3 : 0.3 + (r() < 0.14 ? 3.5 : 0));
    }
  });
  // A farm on the hill, with a row of cypresses up to it
  for (const [x, z, w, d, yaw] of [[62, -196, 12, 8, 0.4], [71, -199, 8, 7, 0.4], [-92, -178, 11, 8, -0.3], [118, -255, 12, 8, 0.2], [-150, -262, 12, 9, -0.5]]) { house(s, r, { x, z, yaw, w, d, floors: 2 }); take(x, z, 8); }
  for (let i = 0; i < 15; i++) for (const side of [-1.7, 1.7]) tree(s, r, 'cypress', 58 - i * 3.6 + side, -189 + i * 4.4, 0.95 + r() * 0.3, 0);
  // Vineyards: long rows of low bushes
  for (const [cx, cz, turn, rows, long] of [[92, -168, 0.35, 13, 34], [-70, -150, -0.3, 11, 30], [28, -216, 0.15, 12, 36], [-128, -205, -0.5, 12, 40]]) for (let i = 0; i < rows; i++) for (let j = 0; j < long / 2.4; j++) {
    const a = (i - rows / 2) * 2.6, b = (j - long / 4.8) * 2.4, x = cx + a * cos(turn) - b * sin(turn), z = cz + a * sin(turn) + b * cos(turn);
    s.puff([x, land(x, z) + 0.75, z], [0.7, 0.85, 1.35], green(r, 'oak'), { detail: 0 });
    take(x, z, 0.5);
  }
  // Life along the quay: trees, lamps, parasols, and boats
  for (let x = -58; x < 54; x += 8.2) if (abs(x - crossing) > 5) tree(s, r, 'oak', x + r() * 2, farBank(x) - 2.4, 0.85, 1, QUAY);
  for (let x = -54; x < 52; x += 8.2) {
    const z = farBank(x) - 1;
    s.tube([[x, QUAY, z, 0.07], [x, QUAY + 3.2, z, 0.05]], IRON, 4);
    s.puff([x, QUAY + 3.4, z], [0.22, 0.26, 0.22], times(LIGHT, 1.5), { kind: GLOW, bumps: 0, shade: 0, detail: 0 });
  }
  for (let i = 0; i < 12; i++) {
    const x = -38 + i * 3.1 + r(), z = farBank(x) - 2.6 - r() * 1.2, cloth = [PALE, paint('#b5492a'), paint('#d8a13c')][i % 3], first = s.count;
    if (abs(x - crossing) < 5) continue;
    s.tube([[x, QUAY, z, 0.05], [x, QUAY + 2.4, z, 0.04]], IRON, 4);
    s.point([x, QUAY + 2.9, z], [0, 1, 0], cloth);
    for (let k = 0; k < 8; k++) { const a = (k / 8) * 2 * PI; s.point([x + cos(a) * 1.35, QUAY + 2.3, z + sin(a) * 1.35], [cos(a) * 0.4, 0.9, sin(a) * 0.4], times(cloth, k % 2 ? 1 : 0.86)); }
    for (let k = 0; k < 8; k++) s.index.push(first, first + 1 + ((k + 1) % 8), first + 1 + k);
  }
  for (let i = 0; i < 13; i++) { const x = -52 + i * 8 + r() * 4; if (abs(x - crossing) > 5) boat(s, r, x, farBank(x) + 1.8 + r() * (i % 4 ? 1.5 : 9), (r() - 0.5) * 0.5); }
  for (const [x, z, yaw] of [[9, -72, 0.5], [-27, -64, -0.4], [-6, -91, 0.2], [44, -80, -0.7]]) boat(s, r, x, z, yaw);
  // Trees in town, on the hills, and in the garden
  for (let i = 0; i < 260; i++) {
    const x = -72 + r() * 140, d = 9 + r() * 82, z = farBank(x) - d;
    if (free(x, z, 1.6)) { tree(s, r, ['oak', 'cypress', 'olive', 'poplar', 'oak', 'gold'][floor(r() * 6)], x, z, 0.65 + r() * 0.5, 1); take(x, z, 1.4); }
  }
  for (let i = 0; i < 1500; i++) {
    const far = r() ** 0.8, x = (r() * 2 - 1) * (110 + 260 * far), d = 62 + far * 285, z = farBank(x) - d, wood = noise(x * 0.021, z * 0.021, 7) + 0.25 * noise(x * 0.09, z * 0.09, 2);
    if (wood > 0.12 + r() * 0.25 && free(x, z, 1)) tree(s, r, r() < 0.12 ? 'cypress' : r() < 0.2 ? 'gold' : 'oak', x, z, 0.9 + far * 1.1 + r() * 0.5, 0);
  }
  for (let i = 0; i < 260; i++) {
    const x = (r() * 2 - 1) * 78, t = r(), z = mix(EDGE - 7, nearBank(x) + 1.5, t), middle = abs(x) < 15 + 16 * t;
    if ((middle && r() < 0.86) || !free(x, z, 1.5) || abs(x - crossing) < 4) continue;
    // Only low trees in the middle, so that the town stays in view
    tree(s, r, middle ? 'olive' : ['olive', 'cypress', 'oak', 'olive', t < 0.45 ? 'poplar' : 'oak', 'pine'][floor(r() * 6)], x, z, middle ? 0.42 + r() * 0.15 : 0.6 + r() * 0.45, 1, land(x, z), 0.2 + 0.008 * (EDGE - z));
    take(x, z, 1.5);
  }
  s.part('terrace');
  // Two trees frame the view. They are low enough to leave the sun on the office floor.
  leafyTree(s, r, { x: -12.6, z: -17.6, height: 3.9, wide: 2.5, leaves: 230, size: 0.11, lean: 0.8, color: green(r, 'olive') });
  leafyTree(s, r, { x: 13.6, z: -17.8, height: 4.4, wide: 2.7, leaves: 240, size: 0.115, lean: -0.8, color: green(r, 'olive') });
  terrace(s, r);
  s.part('floor');
  s.quad([-20, 0, -7.9], [20, 0, -7.9], [20, 0, EDGE], [-20, 0, EDGE], paint('#b3a48f'));
  return s;
}
