// Shapes, textures, floor plan, and characters. The materials and furniture are in golden.js.
import * as T from 'three';

export const rng = (s) => () => {
  s |= 0;
  s = (s + 0x6d2b79f5) | 0;
  let t = Math.imul(s ^ (s >>> 15), 1 | s);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
};
export const V = (x, y, z) => new T.Vector3(x, y, z);

export function roundBox(w, h, d, r, n = r > 0.012 ? 2 : 1) {
  const s = n * 2 + 1,
    g = new T.BoxGeometry(1, 1, 1, s, s, s),
    p = g.attributes.position,
    nn = g.attributes.normal;
  r = Math.min(r, w / 2, h / 2, d / 2);
  const b = [w / 2 - r, h / 2 - r, d / 2 - r],
    v = new T.Vector3(),
    q = new T.Vector3(),
    // The sides stay flat up to the round edges.
    bend = (c) => Math.sign(c) * Math.max(0, (Math.abs(c) * s - 0.5) / n);
  for (let i = 0; i < p.count; i++) {
    v.fromBufferAttribute(p, i);
    q.set(bend(v.x), bend(v.y), bend(v.z)).normalize();
    p.setXYZ(i, b[0] * Math.sign(v.x) + q.x * r, b[1] * Math.sign(v.y) + q.y * r, b[2] * Math.sign(v.z) + q.z * r);
    nn.setXYZ(i, q.x, q.y, q.z);
  }
  g.userData.round = r;
  return g;
}

/**
 * The flat sides of a shape. Each has a range of points, and a rectangle: a corner, two edges, and a direction.
 * place holds where each point lies in that rectangle, from 0 to 1.
 */
function flatSides({ index, groups, attributes: { position, normal }, userData }, matrix, place) {
  const at = [position.getX, position.getY, position.getZ], to = [normal.getX, normal.getY, normal.getZ], sides = [];
  const ranges = groups.map(({ start, count }) => index.array.slice(start, start + count).reduce(([a, b], n) => [Math.min(a, n), Math.max(b, n)], [Infinity, 0]));
  for (const [from, last] of ranges.length ? ranges : [[0, position.count - 1]]) {
    const sums = [0, 0, 0];
    for (let i = from; i <= last; i++) for (let a = 0; a < 3; a++) sums[a] += to[a].call(normal, i);
    const mean = sums.map((sum) => sum / (last - from + 1)), up = mean.findIndex((m) => Math.abs(m) > 0.7);
    if (up < 0 || (userData.round ? userData.round > 0.03 : Math.abs(mean[up]) < 0.9999)) continue;
    const [a, b] = [0, 1, 2].filter((axis) => axis !== up), lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
    for (let i = from; i <= last; i++) for (let axis = 0; axis < 3; axis++) {
      const c = at[axis].call(position, i);
      lo[axis] = Math.min(lo[axis], c);
      hi[axis] = Math.max(hi[axis], c);
    }
    if (Math.max(hi[a] - lo[a], hi[b] - lo[b]) < 0.1) continue; // so small that light at its corners is enough
    const level = mean[up] > 0 ? hi[up] : lo[up], point = (s, t) => { const p = [0, 0, 0]; p[up] = level; p[a] = s; p[b] = t; return V(...p).applyMatrix4(matrix); };
    for (let i = from; i <= last; i++) place(i, (at[a].call(position, i) - lo[a]) / (hi[a] - lo[a]), (at[b].call(position, i) - lo[b]) / (hi[b] - lo[b]));
    const corner = point(lo[a], lo[b]), facing = [0, 0, 0];
    facing[up] = Math.sign(mean[up]);
    sides.push({ from, last, corner, across: point(hi[a], lo[b]).sub(corner), along: point(lo[a], hi[b]).sub(corner), facing: V(...facing).transformDirection(matrix) });
  }
  return sides;
}

export function canvasTex(w, h, draw, { repeat } = {}) {
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  draw(c.getContext('2d'), w, h);
  const t = new T.CanvasTexture(c);
  t.colorSpace = T.SRGBColorSpace;
  if (repeat) t.wrapS = t.wrapT = T.RepeatWrapping;
  t.anisotropy = 8;
  return t;
}
/** The wall board. Returns the texture and a function that redraws it for a new set of steps. */
export function boardTex(o) {
  const texture = canvasTex(1344, 640, () => {}),
    c = texture.image.getContext('2d');
  // Steps can have long names, so break them into lines. A word that is too wide on its own gets squeezed.
  const wrap = (text, width) =>
    text.split(' ').reduce((lines, word) => {
      const longer = `${lines.at(-1)} ${word}`.trim();
      return lines[0] === '' || c.measureText(longer).width <= width ? [...lines.slice(0, -1), longer] : [...lines, word];
    }, ['']);
  const draw = (title, steps) => {
    c.fillStyle = o.bg;
    c.fillRect(0, 0, 1344, 640);
    c.fillStyle = o.ink;
    c.font = `700 92px ${o.font}`;
    c.fillText(title, 64, 142, 1216);
    steps.forEach(([name, state], i) => {
      const x = 64 + i * 308;
      c.fillStyle = o.bars[state] ?? o.bars.Next;
      c.fillRect(x, 226, 280, 12);
      c.fillStyle = o.ink;
      c.font = `600 42px ${o.font}`;
      const lines = wrap(name, 280).slice(0, 4);
      lines.forEach((line, n) => c.fillText(line, x, 320 + n * 50, 280));
      c.globalAlpha = 0.75;
      c.font = `400 36px ${o.font}`;
      c.fillText(state, x, 322 + lines.length * 50);
      c.globalAlpha = 1;
    });
    texture.needsUpdate = true;
  };
  return [texture, draw];
}
/** A code editor with a few lines of Python. */
export function screenTex(lines, name, n) {
  return canvasTex(640, 366, (c, w, h) => {
    const rect = (color, ...at) => { c.fillStyle = color; c.fillRect(...at); }, write = (color, text, x, y) => { c.fillStyle = color; c.fillText(text, x, y); };
    rect('#1b2126', 0, 0, w, h);
    rect('#13181c', 0, 0, 132, h);
    rect('#262e34', 0, 0, w, 26);
    rect('#1b2126', 140, 4, 128, 22);
    c.font = '600 14px ui-monospace, Consolas, Menlo, monospace';
    write('#e8dfce', name, 152, 20);
    ['main.py', 'quiz.py', 'scores.py', 'test_quiz.py', 'README.md'].forEach((file, i) => write(file === name ? '#e8dfce' : '#7d8a8f', file, 14, 52 + i * 22));
    lines.forEach((line, i) => {
      const y = 50 + i * 21;
      write('#4d5a60', String(i + 1).padStart(2), 142, y);
      let x = 174;
      for (const word of line.match(/#.*|"[^"]*"|\w+|\s+|./g) ?? []) {
        write(word[0] === '#' ? '#7d8a8f' : word[0] === '"' ? '#9fcf9a' : /^(def|for|in|if|else|return|import|from|while|print|assert|not|and)$/.test(word) ? '#e6b45e' : /^\d/.test(word) ? '#e08a63' : '#d8d2c6', word, x, y);
        x += c.measureText(word).width;
      }
    });
    rect('#e6b45e', 174, 56 + (n + 6) * 21, 8, 15);
  });
}

/** Give a shape its pattern in real size. The grain runs along its longest side, and every board is cut from another place. */
function measure(g, size, r) {
  const { position: p, uv } = g.attributes, grain = size.indexOf(Math.max(...size)), from = [r() * 2.4, Math.floor(r() * 8) * 0.15 + 0.075], at = [p.getX, p.getY, p.getZ];
  g.groups.forEach(({ start, count }, side) => {
    const [a, b] = [0, 1, 2].filter((axis) => axis !== side >> 1).sort((x, y) => (y === grain) - (x === grain) || size[y] - size[x]);
    for (const i of new Set(g.index.array.slice(start, start + count))) uv.setXY(i, at[a].call(p, i) + from[0], at[b].call(p, i) + from[1]);
  });
  return g;
}
/** The same for round things: the grain runs from bottom to top. */
function measureRound(g, radius, height, r) {
  const { position: p, uv } = g.attributes, [side] = g.groups, last = g.index.array.slice(side.start, side.start + side.count).reduce((m, n) => Math.max(m, n), 0), from = [r() * 2.4, Math.floor(r() * 8) * 0.15 + 0.075];
  for (let i = 0; i < p.count; i++) if (i <= last) uv.setXY(i, uv.getY(i) * height + from[0], uv.getX(i) * 2 * Math.PI * radius + from[1]); else uv.setXY(i, p.getX(i) + from[0], p.getZ(i) + from[1]);
  return g;
}
/** A soft cushion: round edges, and fuller in the middle. */
export function cushion(w, h, d, r, full = 0.25) {
  const g = new T.BoxGeometry(1, 1, 1, 12, 6, 12), { position: p, normal, uv } = g.attributes, half = [w / 2, h / 2, d / 2], v = V(0, 0, 0), q = V(0, 0, 0);
  // Put more points near the edges, where the shape bends.
  const place = (c) => Math.sin(c * Math.PI) / 2;
  for (let i = 0; i < p.count; i++) {
    v.fromBufferAttribute(p, i);
    v.set(place(v.x) * w, place(v.y) * h, place(v.z) * d);
    q.set(...[v.x, v.y, v.z].map((c, a) => Math.sign(c) * Math.max(0, Math.abs(c) - half[a] + r)));
    const crown = (1 - (v.x / half[0]) ** 4) * (1 - (v.z / half[2]) ** 4);
    v.sub(q).add(q.normalize().multiplyScalar(r));
    v.y *= 1 + full * crown;
    p.setXYZ(i, v.x, v.y, v.z);
  }
  g.computeVertexNormals();
  // The six sides have their own points, so join the light across the edges.
  const same = new Map(), key = (i) => [p.getX(i), p.getY(i), p.getZ(i)].map((c) => Math.round(c * 5000)).join();
  for (let i = 0; i < p.count; i++) same.set(key(i), (same.get(key(i)) ?? V(0, 0, 0)).add(v.fromBufferAttribute(normal, i)));
  for (let i = 0; i < p.count; i++) { const n = v.copy(same.get(key(i))).normalize(); normal.setXYZ(i, n.x, n.y, n.z); }
  g.groups.forEach(({ start, count }, side) => { const [a, b] = [[2, 1], [0, 2], [0, 1]][side >> 1], at = [p.getX, p.getY, p.getZ]; for (const i of new Set(g.index.array.slice(start, start + count))) uv.setXY(i, at[a].call(p, i), at[b].call(p, i)); });
  g.clearGroups();
  return g;
}
/** Bend a shape around the person who leans on it. */
export function bent(g, much) {
  const { position: p, normal } = g.attributes;
  for (let i = 0; i < p.count; i++) { const x = p.getX(i), n = V(normal.getX(i) - 2 * much * x * normal.getZ(i), normal.getY(i), normal.getZ(i)).normalize(); p.setZ(i, p.getZ(i) + much * x * x); normal.setXYZ(i, n.x, n.y, n.z); }
  g.clearGroups();
  return g;
}

class Kit {
  constructor() {
    this.root = new T.Group();
    this.at = this.root;
    this.mats = {};
    this.ticks = [];
    this.movers = [];
    this.sides = []; // every flat side of the furniture, once merge() ran
    this.random = rng(11);
  }
  mat(key, make) {
    return this.mats[key] || (this.mats[key] = make());
  }
  // look: a material, or a shared material with an own color
  add(geo, look, x = 0, y = 0, z = 0, rx = 0, ry = 0, rz = 0) {
    const mat = look.material ?? look, m = new T.Mesh(geo, mat);
    m.userData.tint = look.tint;
    m.position.set(x, y, z);
    m.rotation.set(rx, ry, rz);
    m.castShadow = !(mat.transparent || mat.userData.noCast);
    m.receiveShadow = true;
    this.at.add(m);
    return m;
  }
  // y is the bottom of the shape for box and cyl, the centre for ball
  box(w, h, d, mat, x = 0, y = 0, z = 0, r = 0, ry = 0) {
    return this.add(measure(r ? roundBox(w, h, d, r) : new T.BoxGeometry(w, h, d), [w, h, d], this.random), mat, x, y + h / 2, z, 0, ry);
  }
  cyl(r1, r2, h, mat, x = 0, y = 0, z = 0, seg = 28) {
    return this.add(measureRound(new T.CylinderGeometry(r1, r2, h, seg), r2, h, this.random), mat, x, y + h / 2, z);
  }
  ball(r, mat, x = 0, y = 0, z = 0, sx = 1, sy = 1, sz = 1, seg = 24) {
    const m = this.add(new T.SphereGeometry(r, seg, Math.ceil(seg * 0.7)), mat, x, y, z);
    m.scale.set(sx, sy, sz);
    return m;
  }
  ring(r, t, mat, x, y, z, rx = 0, ry = 0, seg = 64) {
    return this.add(new T.TorusGeometry(r, t, 10, seg), mat, x, y, z, rx, ry);
  }
  rod(a, b, r, mat, seg = 10) {
    const d = b.clone().sub(a),
      m = this.add(measureRound(new T.CylinderGeometry(r, r, d.length(), seg), r, d.length(), this.random), mat);
    m.position.copy(a).addScaledVector(d, 0.5);
    m.quaternion.setFromUnitVectors(V(0, 1, 0), d.normalize());
    return m;
  }
  /** A floor of square slabs, each turned another way so the pattern does not repeat. */
  floor(w, d, size, mat, x, y, z) {
    const at = [], uv = [], index = [];
    for (let j = 0; j < d / size; j++) for (let i = 0; i < w / size; i++) {
      const n = at.length / 3, turn = Math.floor(this.random() * 4), flip = this.random() < 0.5;
      [[0, 0], [1, 0], [1, 1], [0, 1]].forEach(([a, b], c, all) => {
        at.push((i + a) * size - w / 2, (j + b) * size - d / 2, 0);
        const [u, v] = all[(c + turn) % 4];
        uv.push((flip ? v : u) * size, (flip ? u : v) * size);
      });
      index.push(n, n + 1, n + 2, n, n + 2, n + 3);
    }
    const g = new T.BufferGeometry().setAttribute('position', new T.Float32BufferAttribute(at, 3)).setAttribute('uv', new T.Float32BufferAttribute(uv, 2)).setIndex(index);
    g.setAttribute('normal', new T.Float32BufferAttribute(at.map((_, n) => (n % 3 === 2 ? 1 : 0)), 3));
    const m = this.add(g, mat, x, y, z, -Math.PI / 2);
    m.castShadow = false;
    return m;
  }
  group(x, y, z, ry, fn, dyn) {
    const g = new T.Group(),
      p = this.at;
    g.position.set(x, y, z);
    g.rotation.y = ry;
    g.userData.dyn = dyn;
    p.add(g);
    this.at = g;
    fn && fn(g);
    this.at = p;
    return g;
  }
  /** Fit the sun's picture of the room to the part it can reach, so none of the picture is wasted. */
  shadow(sun, lo, hi, width) {
    const view = new T.Matrix4().lookAt(sun.position, sun.target.position, V(0, 1, 0)).setPosition(sun.position).invert();
    const { min, max } = new T.Box3(V(...lo), V(...hi)).applyMatrix4(view), { shadow } = sun;
    Object.assign(shadow.camera, { left: min.x, right: max.x, bottom: min.y, top: max.y, near: -20, far: -min.z });
    shadow.mapSize.set(width, Math.round((width * (max.y - min.y)) / (max.x - min.x)));
    sun.castShadow = true;
    shadow.bias = -0.0001;
    shadow.normalBias = 0.015;
    this.sun = sun;
  }
  // Static meshes that share a material become one draw call.
  merge() {
    this.root.updateMatrixWorld(true);
    const sets = new Map(),
      kill = [];
    const walk = (o, pid) => {
      if (o.userData.dyn) return;
      pid = o.userData.pid ?? pid;
      if (o.isMesh) {
        const k = [o.material.uuid, o.castShadow, o.userData.norefl, pid].join();
        if (!sets.has(k)) sets.set(k, []);
        sets.get(k).push(o);
        kill.push(o);
        o.userData.pid = pid;
      }
      o.children.forEach((c) => walk(c, pid));
    };
    walk(this.root);
    const out = [...sets.values()].map((list) => this.join(list, (o) => o.matrixWorld, true));
    kill.forEach((o) => o.parent.remove(o));
    out.forEach((m) => this.root.add(m));
  }
  // Same idea for a character, but each arm, leg, and head stays separate so it can still move.
  fuse(group) {
    const sets = new Map();
    for (const o of [...group.children]) {
      if (!o.isMesh) {
        this.fuse(o);
        continue;
      }
      const k = o.material.uuid;
      if (!sets.has(k)) sets.set(k, []);
      sets.get(k).push(o);
      o.updateMatrix();
      group.remove(o);
    }
    for (const list of sets.values()) group.add(this.join(list, (o) => o.matrix));
  }
  join(list, matrix, still) {
    const P = [],
      N = [],
      U = [],
      I = [],
      C = [],
      spots = [], // where each point lies on its flat side, or -1
      sides = [],
      nm = new T.Matrix3(),
      v = new T.Vector3();
    for (const o of list) {
      const g = o.geometry,
        a = g.attributes,
        to = matrix(o),
        first = P.length / 3;
      nm.getNormalMatrix(to);
      for (let i = 0; i < a.position.count; i++) {
        v.fromBufferAttribute(a.position, i).applyMatrix4(to);
        P.push(v.x, v.y, v.z);
        v.fromBufferAttribute(a.normal, i).applyMatrix3(nm).normalize();
        N.push(v.x, v.y, v.z);
        U.push(a.uv ? a.uv.getX(i) : 0, a.uv ? a.uv.getY(i) : 0);
        if (o.userData.tint) C.push(...o.userData.tint);
        spots.push(-1, -1);
      }
      for (const n of g.index.array) I.push(n + first);
      if (still) for (const side of flatSides(g, to, (i, s, t) => spots.splice((first + i) * 2, 2, s, t))) sides.push({ ...side, from: side.from + first, last: side.last + first });
      g.dispose();
    }
    const g = new T.BufferGeometry();
    g.setAttribute('position', new T.Float32BufferAttribute(P, 3));
    g.setAttribute('normal', new T.Float32BufferAttribute(N, 3));
    g.setAttribute('uv', new T.Float32BufferAttribute(U, 2));
    if (C.length) g.setAttribute('color', new T.BufferAttribute(Uint16Array.from(C, (c) => c * 65535 + 0.5), 4, true));
    g.setIndex(I);
    const s = list[0],
      m = new T.Mesh(g, s.material);
    if (still) {
      g.setAttribute('spot', new T.Float32BufferAttribute(spots, 2));
      this.sides.push(...sides.map((side) => ({ ...side, mesh: m })));
    }
    m.castShadow = s.castShadow;
    m.receiveShadow = true;
    m.renderOrder = s.material.userData.order ?? 0;
    m.userData.norefl = s.userData.norefl;
    m.userData.pid = s.userData.pid;
    return m;
  }
}

/* ---------- floor plan ---------- */
// The first six are always here. Agents 4 to 7 sit down when you add them from the office computer.
export const AGENTS = [
  {
    id: 'builder',
    name: 'Builder',
    x: -8,
    z: -6.34,
    rot: 0,
    skin: '#f0bd97',
    hair: '#231a22',
    hs: 'cap',
  },
  {
    id: 'fixer',
    name: 'Fixer',
    x: -5.6,
    z: -6.34,
    rot: 0,
    skin: '#7d4a30',
    hair: '#b4431d',
    hs: 'curly',
    headphones: true,
  },
  {
    id: 'upgrader',
    name: 'Upgrader',
    x: -3.2,
    z: -6.34,
    rot: 0,
    skin: '#c98d63',
    hair: '#3b2440',
    hs: 'bun',
    glasses: true,
  },
  {
    id: 'manager',
    name: 'Manager',
    x: 1.7,
    z: -6.44,
    rot: 0,
    skin: '#e8b48c',
    hair: '#1c1512',
    hs: 'short',
  },
  {
    id: 'secretary',
    name: 'Secretary',
    x: -3,
    z: 1.56,
    rot: 0,
    skin: '#8a5636',
    hair: '#2a1712',
    hs: 'long',
  },
  {
    id: 'reviewer',
    name: 'Reviewer',
    x: 8.44,
    z: 1.4,
    rot: -Math.PI / 2,
    skin: '#eab58e',
    hair: '#d9a441',
    hs: 'short',
    glasses: true,
  },
  ...[
    [-7.95, -2.16, Math.PI - 0.1, '#d99b6c', '#1b1b22', 'long', 1],
    [-5.55, -2.16, Math.PI, '#f6c9a4', '#7a3b1d', 'short', 5],
    [-3.15, -2.16, Math.PI + 0.1, '#6b4226', '#17110f', 'curly', 0],
    [-7.6, 0.94, Math.PI, '#c98558', '#4a2c1d', 'bun', 2],
  ].map(([x, z, rot, skin, hair, hs, look], n) => ({
    id: `agent-${n + 4}`,
    name: `Agent ${n + 4}`,
    ...{ x, z, rot, skin, hair, hs, look },
    say: 'I have a desk, but no job yet. Version 1 uses three agents: the Builder, the Fixer, and the Upgrader.',
  })),
];
export const PLANTS = [
  [-1.75, -7.1, 1],
  [3.75, -7.1, 1],
  [5.35, -7.2, 0.9],
  [9.3, -7.3, 0.9],
  [-5.4, 1.9, 1],
  [4.6, 4.2, 1.2],
  [-9.2, 1.1, 1],
  [9.2, 5.6, 1.1],
];
// centre x, centre z, half width, half depth
export const SOLID = [
  [-8, -5.6, 0.95, 0.5],
  [-5.6, -5.6, 0.95, 0.5],
  [-3.2, -5.6, 0.95, 0.5],
  [-8, -2.9, 0.95, 0.5],
  [-5.6, -2.9, 0.95, 0.5],
  [-3.2, -2.9, 0.95, 0.5],
  [-7.6, 0.2, 0.95, 0.5],
  [1.7, -5.7, 1.1, 0.5],
  [-3, 2.3, 1.7, 0.55],
  [7.7, 1.4, 0.5, 1.1],
  [7.4, -7, 1.1, 0.5],
  [8, -3.05, 1.2, 0.5],
  [9.6, -5, 0.3, 1.2],
  [0, -1.8, 1.5, 1.5],
  [4.6, -5.8, 0.1, 2.2],
  [7.95, -2.2, 2.05, 0.1],
  [-8.9, 4.6, 0.55, 1.3],
  [-7.1, 4.6, 0.5, 0.6],
  [7.6, -5.95, 0.3, 0.3],
  [-4.9, 11.68, 1.2, 0.25],
  [4.9, 11.68, 1, 0.25],
  ...AGENTS.map((a) => [a.x, a.z, 0.35, 0.35]),
  ...PLANTS.map((p) => [p[0], p[1], 0.3, 0.3]),
];

export function buildOffice(S, renderer, scene) {
  const k = new Kit();
  k.renderer = renderer;
  k.scene = scene;
  S.room(k);
  [-8, -5.6, -3.2].forEach((x, i) => {
    k.group(x, 0, -5.6, 0, () => S.desk(k, i));
    k.group(x, 0, -2.9, Math.PI, () => S.desk(k, i + 6));
  });
  k.group(1.7, 0, -5.7, 0, () => S.desk(k, 3, 'exec'));
  k.group(-7.6, 0, 0.2, Math.PI, () => S.desk(k, 7));
  k.group(-3, 0, 2.3, 0, () => S.desk(k, 4, 'wide'));
  k.group(7.7, 0, 1.4, -Math.PI / 2, () => S.desk(k, 5, 'exec'));
  AGENTS.forEach(({ x, z, rot }, i) => k.group(x, 0, z, rot, () => S.chair(k, i)));
  k.group(7.4, 0, -7, Math.PI, () => S.desk(k, 9, 'exec'));
  k.group(7.6, 0, -5.95, Math.PI - 0.5, () => S.chair(k, 9));
  k.group(8, 0, -3.05, Math.PI, () => S.sofa(k, 0));
  k.group(-8.9, 0, 4.6, Math.PI / 2, () => S.sofa(k, 1));
  k.group(-7.1, 0, 4.6, 0, () => S.table(k));
  k.group(0, 0, -1.8, 0, () => S.globe(k));
  k.group(0.95, 0, -7.9, 0, () => S.board(k));
  S.glass(k);
  PLANTS.forEach(([x, z, s], i) =>
    k.group(x, 0, z, i * 1.9, (g) => {
      g.scale.setScalar(s);
      g.userData.pid = i;
      S.plant(k, i);
    }),
  );
  k.group(9.7, 0, -5, -Math.PI / 2, () => S.shelf(k));
  k.agents = AGENTS.map((a, i) => {
    let h;
    const g = k.group(
      a.x,
      0,
      a.z,
      a.rot,
      () => {
        h = S.person(k, { ...a, i: a.look ?? i, seated: true });
      },
      true,
    );
    h.g = g;
    return h;
  });
  let h;
  const g = k.group(
    0,
    0,
    5.4,
    Math.PI,
    () => {
      h = S.person(k, { player: true, skin: '#a5673f', hair: '#3a2440', hs: 'curly', i: 6 });
    },
    true,
  );
  h.g = g;
  k.player = h;
  k.movers.push({ meshes: [h.mesh], center: (h.center = V(0, 0.9, 0)), radius: 1.05 });
  Object.values(k.trophies).forEach((g) => k.fuse(g));
  k.merge();
  k.norefl = k.root.children.filter((m) => m.userData.norefl);
  k.plants = k.root.children.filter((m) => m.userData.pid !== undefined);
  return k;
}
