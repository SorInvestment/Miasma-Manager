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

export function roundBox(w, h, d, r, n = 2) {
  const s = n * 2 + 1,
    g = new T.BoxGeometry(1, 1, 1, s, s, s),
    p = g.attributes.position,
    nn = g.attributes.normal;
  r = Math.min(r, w / 2, h / 2, d / 2);
  const b = [w / 2 - r, h / 2 - r, d / 2 - r],
    v = new T.Vector3(),
    q = new T.Vector3();
  for (let i = 0; i < p.count; i++) {
    v.fromBufferAttribute(p, i);
    q.copy(v).normalize();
    p.setXYZ(i, b[0] * Math.sign(v.x) + q.x * r, b[1] * Math.sign(v.y) + q.y * r, b[2] * Math.sign(v.z) + q.z * r);
    nn.setXYZ(i, q.x, q.y, q.z);
  }
  return g;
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
export function woodTex(base, dark, seed = 1, planks = 1) {
  return canvasTex(
    512,
    512,
    (c, w, h) => {
      const r = rng(seed);
      c.fillStyle = base;
      c.fillRect(0, 0, w, h);
      const pw = w / planks;
      for (let p = 0; p < planks; p++) {
        c.save();
        c.beginPath();
        c.rect(p * pw, 0, pw, h);
        c.clip();
        c.globalAlpha = r() * 0.16;
        c.fillStyle = dark;
        c.fillRect(p * pw, 0, pw, h);
        c.strokeStyle = dark;
        for (let i = 0; i < 150 / planks + 14; i++) {
          c.globalAlpha = 0.05 + r() * 0.15;
          c.lineWidth = 0.5 + r() * 2.2;
          let x = p * pw + r() * pw,
            a = r() * 7,
            f = 1 + Math.floor(r() * 2);
          c.beginPath();
          for (let y = 0; y <= h; y += 16) c.lineTo(x + Math.sin((y / h) * 6.283 * f + a) * 5, y);
          c.stroke();
        }
        c.restore();
        if (planks > 1) {
          c.globalAlpha = 0.5;
          c.fillStyle = dark;
          c.fillRect(p * pw, 0, 1.5, h);
        }
      }
    },
    { repeat: true },
  );
}
export function noiseTex(base, specks, seed = 2, n = 5000, size = 2) {
  return canvasTex(
    512,
    512,
    (c, w, h) => {
      const r = rng(seed);
      c.fillStyle = base;
      c.fillRect(0, 0, w, h);
      for (let i = 0; i < n; i++) {
        c.globalAlpha = 0.1 + r() * 0.4;
        c.fillStyle = specks[Math.floor(r() * specks.length)];
        const s = 0.5 + r() * size;
        c.beginPath();
        c.ellipse(r() * w, r() * h, s, s * (0.4 + r() * 0.6), r() * 3, 0, 7);
        c.fill();
      }
    },
    { repeat: true },
  );
}

export const ROADMAP = [
  ['Benchmark', 'In progress'],
  ['Engine', 'Later'],
  ['Office computer', 'Later'],
  ['3D office', 'Early preview'],
];
export function boardTex(o) {
  // bg, ink, font, bars[4], dim
  return canvasTex(1344, 640, (c, w, h) => {
    c.fillStyle = o.bg;
    c.fillRect(0, 0, w, h);
    if (o.under) o.under(c, w, h);
    c.fillStyle = o.ink;
    c.font = `700 92px ${o.font}`;
    c.fillText('Roadmap', 64, 142);
    ROADMAP.forEach(([a, b], i) => {
      const x = 64 + i * 308,
        bw = 280;
      c.fillStyle = o.bars[i];
      c.fillRect(x, 226, bw, o.thick || 22);
      c.fillStyle = o.ink;
      c.font = `600 36px ${o.font}`;
      c.fillText(a, x, 316);
      c.globalAlpha = 0.75;
      c.font = `400 31px ${o.font}`;
      c.fillText(b, x, 362);
      c.globalAlpha = 1;
    });
    if (o.over) o.over(c, w, h);
  });
}
export function screenTex(bg, fg, seed) {
  return canvasTex(256, 160, (c, w, h) => {
    const r = rng(seed);
    c.fillStyle = bg;
    c.fillRect(0, 0, w, h);
    for (let y = 16; y < h - 10; y += 13) {
      let x = 14 + Math.floor(r() * 4) * 12;
      for (let k = 0; k < 1 + r() * 3; k++) {
        const l = 14 + r() * 48;
        c.fillStyle = fg[Math.floor(r() * fg.length)];
        c.fillRect(x, y, l, 5);
        x += l + 8;
        if (x > w - 60) break;
      }
    }
  });
}

class Kit {
  constructor() {
    this.root = new T.Group();
    this.at = this.root;
    this.mats = {};
    this.ticks = [];
  }
  mat(key, make) {
    return this.mats[key] || (this.mats[key] = make());
  }
  add(geo, mat, x = 0, y = 0, z = 0, rx = 0, ry = 0, rz = 0) {
    const m = new T.Mesh(geo, mat);
    m.position.set(x, y, z);
    m.rotation.set(rx, ry, rz);
    m.castShadow = !(mat.transparent || mat.userData.noCast);
    m.receiveShadow = true;
    this.at.add(m);
    return m;
  }
  // y is the bottom of the shape for box and cyl, the centre for ball
  box(w, h, d, mat, x = 0, y = 0, z = 0, r = 0, ry = 0) {
    return this.add(r ? roundBox(w, h, d, r) : new T.BoxGeometry(w, h, d), mat, x, y + h / 2, z, 0, ry);
  }
  cyl(r1, r2, h, mat, x = 0, y = 0, z = 0, seg = 28) {
    return this.add(new T.CylinderGeometry(r1, r2, h, seg), mat, x, y + h / 2, z);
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
      m = this.add(new T.CylinderGeometry(r, r, d.length(), seg), mat);
    m.position.copy(a).addScaledVector(d, 0.5);
    m.quaternion.setFromUnitVectors(V(0, 1, 0), d.normalize());
    return m;
  }
  floor(w, d, mat, x, y, z, uv = 1) {
    const g = new T.PlaneGeometry(w, d),
      u = g.attributes.uv;
    for (let i = 0; i < u.count; i++) u.setXY(i, (u.getX(i) * w) / uv, (u.getY(i) * d) / uv);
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
  shadow(l, ext, size) {
    l.castShadow = true;
    l.shadow.mapSize.set(size, size);
    l.shadow.bias = ext > 20 ? -0.002 : -0.0006;
    l.shadow.normalBias = 0.05;
    l.shadow.radius = 4;
    if (ext) {
      const c = l.shadow.camera;
      c.left = c.bottom = -ext;
      c.right = c.top = ext;
      c.near = 1;
      c.far = 60;
    }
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
    const out = [...sets.values()].map((list) => this.join(list, (o) => o.matrixWorld));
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
  join(list, matrix) {
    const P = [],
      N = [],
      U = [],
      nm = new T.Matrix3(),
      v = new T.Vector3();
    for (const o of list) {
      const g = o.geometry.index ? o.geometry.toNonIndexed() : o.geometry,
        a = g.attributes,
        to = matrix(o);
      nm.getNormalMatrix(to);
      for (let i = 0; i < a.position.count; i++) {
        v.fromBufferAttribute(a.position, i).applyMatrix4(to);
        P.push(v.x, v.y, v.z);
        v.fromBufferAttribute(a.normal, i).applyMatrix3(nm).normalize();
        N.push(v.x, v.y, v.z);
        U.push(a.uv ? a.uv.getX(i) : 0, a.uv ? a.uv.getY(i) : 0);
      }
      o.geometry.dispose();
    }
    const g = new T.BufferGeometry();
    g.setAttribute('position', new T.Float32BufferAttribute(P, 3));
    g.setAttribute('normal', new T.Float32BufferAttribute(N, 3));
    g.setAttribute('uv', new T.Float32BufferAttribute(U, 2));
    const s = list[0],
      m = new T.Mesh(g, s.material);
    m.castShadow = s.castShadow;
    m.receiveShadow = true;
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
    z: -6.5,
    rot: 0,
    skin: '#f0bd97',
    hair: '#231a22',
    hs: 'cap',
    say: 'I turn specs into working code. Give me one clear task and I will bring back something you can run.',
    q: [
      [
        'What would you build first?',
        'The task queue. Once I can pick up a job, report on it and hand it over, every other desk in here gets useful.',
      ],
      ['How do you hand off work?', 'I finish, write three lines on what changed, then walk it over to the Reviewer.'],
    ],
  },
  {
    id: 'fixer',
    name: 'Fixer',
    x: -5.6,
    z: -6.5,
    rot: 0,
    skin: '#7d4a30',
    hair: '#b4431d',
    hs: 'curly',
    say: 'Something broken? Show me the error and what you did right before it.',
    q: [
      ['Walk me through a bug hunt', 'Reproduce it, shrink it, then fix the cause. If I cannot reproduce it, I say so.'],
      ['What do you need from me?', 'The error text and the last thing that worked.'],
    ],
  },
  {
    id: 'upgrader',
    name: 'Upgrader',
    x: -3.2,
    z: -6.5,
    rot: 0,
    skin: '#c98d63',
    hair: '#3b2440',
    hs: 'bun',
    say: 'I take things that already work and make them faster or simpler.',
    q: [
      ['Where would you start?', 'I measure first. The slow part is rarely the part people complain about.'],
      ['When do you stop?', 'When the next improvement costs more than it saves you.'],
    ],
  },
  {
    id: 'manager',
    name: 'Manager',
    x: 1.7,
    z: -6.7,
    rot: 0,
    skin: '#e8b48c',
    hair: '#1c1512',
    hs: 'short',
    say: 'I split the work and keep the roadmap behind me honest.',
    q: [
      [
        'What is on the roadmap?',
        'Benchmark is in progress. The 3D office is in early preview. Engine and office computer come later.',
      ],
      ['Who is free right now?', 'Nobody is connected yet, so everybody.'],
    ],
  },
  {
    id: 'secretary',
    name: 'Secretary',
    x: -3,
    z: 1.25,
    rot: 0,
    skin: '#8a5636',
    hair: '#2a1712',
    hs: 'long',
    say: 'Welcome in. Tell me what you need and I will point you to the right desk.',
    q: [
      ['Who should I talk to?', 'New work goes to the Builder, broken things to the Fixer, and anything unclear to the Manager.'],
      ['Any messages for me?', 'None. Your inbox starts when the agents are connected.'],
    ],
  },
  {
    id: 'reviewer',
    name: 'Reviewer',
    x: 8.75,
    z: 1.4,
    rot: -Math.PI / 2,
    skin: '#eab58e',
    hair: '#d9a441',
    hs: 'short',
    say: 'Nothing leaves this office until I have read it.',
    q: [
      ['What do you check?', 'Does it do what was asked, does it break anything else, and can someone understand it next month.'],
      ['Do you ever approve first time?', 'Yes. It is a good day when it happens.'],
    ],
  },
  ...[
    [-7.85, -1.95, Math.PI - 0.3, '#d99b6c', '#1b1b22', 'long', 1],
    [-5.45, -1.95, Math.PI, '#f6c9a4', '#7a3b1d', 'short', 5],
    [-3.05, -1.95, Math.PI + 0.3, '#6b4226', '#17110f', 'curly', 0],
    [-7.6, 1.12, Math.PI, '#c98558', '#4a2c1d', 'bun', 2],
  ].map(([x, z, rot, skin, hair, hs, look], n) => ({
    id: `agent-${n + 4}`,
    name: `Agent ${n + 4}`,
    ...{ x, z, rot, skin, hair, hs, look },
    say: 'I have a desk, but no job yet. Version 1 uses three agents: the Builder, the Fixer, and the Upgrader.',
    q: [],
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
    k.group(x, 0, -6.5, 0, () => S.chair(k, i));
    k.group(x, 0, -2.9, Math.PI, () => S.desk(k, i + 6));
    k.group(x + 0.15, 0, -1.95, Math.PI + 0.3 * (i - 1), () => S.chair(k, i + 6));
  });
  k.group(1.7, 0, -5.7, 0, () => S.desk(k, 3, 'exec'));
  k.group(1.7, 0, -6.7, 0, () => S.chair(k, 3));
  k.group(-7.6, 0, 0.2, Math.PI, () => S.desk(k, 7));
  k.group(-7.6, 0, 1.12, Math.PI, () => S.chair(k, 7));
  k.group(-3, 0, 2.3, 0, () => S.desk(k, 4, 'wide'));
  k.group(-3, 0, 1.25, 0, () => S.chair(k, 4));
  k.group(7.7, 0, 1.4, -Math.PI / 2, () => S.desk(k, 5, 'exec'));
  k.group(8.75, 0, 1.4, -Math.PI / 2, () => S.chair(k, 5));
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
  [...k.agents, k.player].forEach((h) => k.fuse(h.g));
  k.merge();
  k.norefl = k.root.children.filter((m) => m.userData.norefl);
  k.plants = k.root.children.filter((m) => m.userData.pid !== undefined);
  return k;
}

/* ---------- characters ---------- */
// Adult proportions, about 1.75 m. m: {skin, hair, top, pants, shoe, trim, eye}
export function human(k, p, m, o = {}) {
  const seat = p.seated ? 0.43 : 0,
    wide = o.wide || 1,
    seg = o.seg || 24,
    hr = o.head || 0.118;
  const h = { arms: [], legs: [], fore: [], knees: [] };
  h.body = k.group(0, -seat, 0, 0, () => {
    const pts = [
      [0.001, 0.86],
      [0.13, 0.87],
      [0.155, 0.95],
      [0.14, 1.08],
      [0.165, 1.24],
      [0.178, 1.34],
      [0.15, 1.42],
      [0.07, 1.47],
      [0.05, 1.49],
    ].map((a) => new T.Vector2(a[0] * wide, a[1]));
    const t = k.add(new T.LatheGeometry(new T.SplineCurve(pts).getPoints(o.low ? 8 : 26), seg), m.top);
    t.scale.set(1.14, 1, 0.72);
    t.material.side = T.DoubleSide;
    if (m.trim) {
      k.add(new T.CylinderGeometry(0.062, 0.078, 0.05, 20, 1, true), m.trim, 0, 1.475, 0.004);
      const tie = k.box(0.034, 0.3, 0.012, m.trim, 0, 1.12, 0.129 * wide, 0.005);
      tie.rotation.x = 0.09;
    }
    k.cyl(0.047, 0.052, 0.12, m.skin, 0, 1.45, 0, 16);
    h.head = k.group(0, 1.55, 0, 0, () => {
      k.ball(hr, m.skin, 0, 0.09, 0, 0.9, 1.14, 0.98, seg);
      k.ball(hr * 0.72, m.skin, 0, 0.035, 0.022, 0.92, 0.85, 0.9, seg);
      if (m.lip) k.box(0.046, 0.008, 0.01, m.lip, 0, 0.022, hr * 0.9, 0.003);
      if (!o.flat) k.ball(0.017, m.skin, 0, 0.072, hr * 0.98, 0.8, 1.2, 1, 10);
      [-1, 1].forEach((s) => {
        k.ball(0.0125, m.eye, s * 0.041, 0.1, hr * 0.93, 1, 1.25, 0.6, 10);
        k.box(0.034, 0.007, 0.008, m.hair, s * 0.041, 0.128, hr * 0.93, 0.003);
        k.ball(0.024, m.skin, s * hr * 0.9, 0.08, 0, 0.5, 1, 0.8, 10);
      });
      hairdo(k, p.hs, m.hair, hr, seg);
    });
    k.ball(0.16, m.pants, 0, 0.9, 0, 1.06, 0.62, 0.74, seg);
    [-1, 1].forEach((s) => {
      const arm = k.group(s * 0.183 * wide, 1.365, 0, 0, () => {
        k.add(new T.CapsuleGeometry(0.053, 0.25, 6, 16), m.top, 0, -0.135, 0);
        const f = k.group(0, -0.29, 0, 0, () => {
          k.add(new T.CapsuleGeometry(0.047, 0.2, 6, 16), m.top, 0, -0.1, 0);
          k.ball(0.043, m.skin, 0, -0.26, 0, 0.8, 1.15, 0.6, 12);
        });
        h.fore.push(f);
      });
      arm.rotation.z = s * 0.1;
      h.arms.push(arm);
      const leg = k.group(s * 0.085, 0.9, 0, 0, () => {
        k.add(new T.CapsuleGeometry(0.079, 0.34, 4, 16), m.pants, 0, -0.19, 0);
        h.knees.push(
          k.group(0, -0.43, 0, 0, () => {
            k.add(new T.CapsuleGeometry(0.068, 0.33, 4, 14), m.pants, 0, -0.17, 0);
            k.box(0.095, 0.08, 0.25, m.shoe, 0, -0.47, 0.045, 0.035);
          }),
        );
      });
      h.legs.push(leg);
    });
  });
  if (p.seated) {
    h.legs.forEach((l) => (l.rotation.x = -1.5));
    h.knees.forEach((l) => (l.rotation.x = 1.45));
    h.arms.forEach((a) => (a.rotation.x = -0.75));
    h.fore.forEach((a) => (a.rotation.x = -0.85));
  } else h.fore.forEach((a) => (a.rotation.x = -0.18));
  h.kind = 'human';
  return h;
}
function hairdo(k, hs, mat, r, seg) {
  const cap = (sc, th, tilt, y = 0.095) => {
    const c = k.add(new T.SphereGeometry(r * sc, seg, 14, 0, 6.2832, 0, th), mat, 0, y, -0.006, -tilt);
    c.scale.set(0.93, 1.14, 1.02);
  };
  if (hs === 'curly') {
    const R = rng(9);
    cap(1.07, 1.5, 0.4);
    for (let i = 0; i < 26; i++) {
      const a = R() * 6.28,
        b = R() * 1.45;
      const y = Math.cos(b),
        q = Math.sin(b);
      const z = Math.sin(a) * q * r;
      if (z > r * 0.55 && y < 0.75) continue;
      k.ball(r * 0.34, mat, Math.cos(a) * q * r * 0.92, 0.1 + y * r * 1.12, z - 0.012, 1, 1, 1, 10);
    }
  } else if (hs === 'bun') {
    cap(1.08, 1.6, 0.5);
    k.ball(r * 0.48, mat, 0, 0.2, -r * 0.95, 1, 1, 1, 14);
  } else if (hs === 'long') {
    cap(1.1, 1.65, 0.5);
    k.add(roundBox(r * 1.9, r * 2.3, r * 0.75, r * 0.35), mat, 0, 0.0, -r * 0.62);
  } else if (hs === 'cap') {
    cap(1.1, 1.5, 0.32);
    k.add(roundBox(r * 1.7, 0.03, r * 0.7, 0.014), mat, 0, 0.165, r * 0.62, 0.12);
  } else {
    cap(1.07, 1.45, 0.42);
    k.add(roundBox(r * 1.5, r * 0.5, r * 0.9, r * 0.22), mat, 0.01, 0.2, r * 0.22, -0.1);
  }
}
