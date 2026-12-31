// The Golden hour look: late sun through tall glass, walnut, brass, and polished concrete.
import * as T from 'three';
import { V, boardTex, canvasTex, human, noiseTex, rng, roundBox, screenTex, woodTex } from './kit.js';

const std = (k, key, o) => k.mat(key, () => new T.MeshStandardMaterial({ envMapIntensity: k.env ?? 0.6, ...o }));

// Floor that mirrors the room. kit.reflect carries the mirrored picture.
function mirrorFloor(k, o, r0, r1, blur) {
  k.reflect = { blur, tB: { value: null }, tR: { value: null }, uRes: { value: new T.Vector2(1, 1) } };
  return k.mat('mirror', () => {
    const m = new T.MeshStandardMaterial({ envMapIntensity: 0.15, ...o });
    m.onBeforeCompile = (s) => {
      s.uniforms.tR = k.reflect.tR;
      s.uniforms.tB = k.reflect.tB;
      s.uniforms.uRes = k.reflect.uRes;
      s.fragmentShader =
        'uniform sampler2D tR,tB;uniform vec2 uRes;float hh(vec2 p){return fract(sin(dot(p,vec2(12.99,78.23)))*43758.5);}float nn(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(hh(i),hh(i+vec2(1,0)),f.x),mix(hh(i+vec2(0,1)),hh(i+vec2(1,1)),f.x),f.y);}\n' +
        s.fragmentShader.replace(
          '#include <opaque_fragment>',
          `
        { vec2 su=gl_FragCoord.xy/uRes; float fr=pow(1.-clamp(dot(normal,normalize(vViewPosition)),0.,1.),2.5);
          vec2 wv=(vec2(nn(vMapUv*9.),nn(vMapUv*9.+7.))-.5)*.0008;
          vec3 rr=min(mix(texture2D(tB,su+wv).rgb,texture2D(tR,su+wv*.5).rgb,.12),vec3(5.));
          outgoingLight+=rr*mix(${r0.toFixed(3)},${r1.toFixed(3)},fr); }
        #include <opaque_fragment>`,
        );
    };
    return m;
  });
}
function envFrom(renderer, sky, ground, lights) {
  const s = new T.Scene(),
    g = new T.SphereGeometry(20, 24, 12),
    c = new Float32Array(g.attributes.position.count * 3),
    a = new T.Color(sky),
    b = new T.Color(ground),
    m = new T.Color();
  for (let i = 0; i < c.length / 3; i++) {
    const t = T.MathUtils.smoothstep(g.attributes.position.getY(i), -6, 10);
    m.copy(b)
      .lerp(a, t)
      .toArray(c, i * 3);
  }
  g.setAttribute('color', new T.BufferAttribute(c, 3));
  s.add(new T.Mesh(g, new T.MeshBasicMaterial({ vertexColors: true, side: T.BackSide })));
  lights.forEach(([x, y, z, w, h, col, k]) => {
    const q = new T.Mesh(
      new T.PlaneGeometry(w, h),
      new T.MeshBasicMaterial({ color: new T.Color(col).multiplyScalar(k), side: T.DoubleSide }),
    );
    q.position.set(x, y, z);
    q.lookAt(0, 1, 0);
    s.add(q);
  });
  const p = new T.PMREMGenerator(renderer),
    t = p.fromScene(s, 0.03);
  p.dispose();
  return t;
}
function leafy(k, mat, stem, n, seed, h = 1.5, spread = 0.55, w = 0.1) {
  const r = rng(seed);
  for (let i = 0; i < n; i++) {
    const a = i * 2.4 + r(),
      t = (i + 1) / n,
      y0 = 0.5 + t * h * 0.45,
      len = spread * (1.15 - t * 0.5),
      up = 0.25 + t * 0.75;
    const p0 = V(0, y0, 0),
      p1 = V(Math.cos(a) * len, y0 + len * up * 1.2, Math.sin(a) * len);
    k.rod(p0, p1, 0.007, stem, 5);
    const leaf = k.add(leafGeo(w * (1 + r() * 0.7), 0.3 + r() * 0.2), mat);
    leaf.position.copy(p1);
    leaf.rotation.order = 'YXZ';
    leaf.rotation.set(0.35 + r() * 0.6 - t * 0.5, -a + Math.PI / 2, (r() - 0.5) * 0.5);
  }
}
function leafGeo(w, l) {
  const g = new T.PlaneGeometry(1, 1, 4, 8),
    p = g.attributes.position;
  for (let i = 0; i < p.count; i++) {
    const u = p.getX(i) * 2,
      v = p.getY(i) + 0.5,
      s = Math.sin(Math.pow(v, 0.75) * Math.PI);
    p.setXYZ(i, u * w * s, -v * v * l * 0.55 + Math.abs(u) * w * s * 0.35, v * l);
  }
  g.computeVertexNormals();
  return g;
}
const animLeaf = (o) => ({ side: T.DoubleSide, ...o });

export const golden = {
  post: {
    ao: 1,
    rad: 0.9,
    th: 1.15,
    bloom: 0.2,
    expo: 0.92,
    sat: 1.06,
    vig: 0.5,
    lift: [0.004, 0.002, 0.006],
    gain: [1.03, 1, 0.95],
  },
  cam: { fov: 46, dist: 4.3, h: 1.55, pitch: 0.13, yaw: 0.16 },
  bg: '#f3cfa0',
  front: 12,
  room(k) {
    k.env = 0.55;
    k.scene.environment = (k.envRT = envFrom(k.renderer, '#c9d3dc', '#8a6a4c', [
      [0, 5, -16, 30, 8, '#ffd9a0', 5],
      [-14, 6, 0, 8, 6, '#fff0dc', 1.5],
    ])).texture;
    k.scene.fog = new T.Fog('#f0c492', 16, 60);
    const wal = std(k, 'walnut', { map: woodTex('#83603f', '#3a2415', 4), roughness: 0.48 }),
      oak = std(k, 'oak', { map: woodTex('#b98654', '#7b4f2a', 7), roughness: 0.55 });
    const plaster = std(k, 'plaster', { map: noiseTex('#e9e0d2', ['#d8ccba', '#f5efe5'], 5, 3000, 5), roughness: 0.95 }),
      steel = std(k, 'steel', { color: '#1d1b1a', roughness: 0.42, metalness: 0.75 });
    const conc = noiseTex('#a69c8f', ['#7f766b', '#c4baac', '#d6cdc0', '#6d655c'], 11, 9000, 2.2);
    const fl = k.floor(20, 20, mirrorFloor(k, { map: conc, roughness: 0.5 }, 0.13, 1.1, 1.5), 0, 0, 2, 3);
    fl.userData.norefl = true;
    // tall glazing across the whole back wall
    for (let x = -10; x <= 10.01; x += 2.5) k.box(0.09, 4.9, 0.2, steel, x, 0, -8);
    [0, 3.55, 4.8].forEach((y) => k.box(20, 0.1, 0.2, steel, 0, y, -8));
    k.box(5.3, 4.8, 0.3, wal, 0.95, 0, -8.02);
    // slatted walnut wall on the left, plaster and a large canvas on the right
    k.box(0.2, 5, 20, std(k, 'dark', { color: '#1c110b', roughness: 0.9 }), -10.15, 0, 2);
    for (let z = -7.8; z < 12; z += 0.32)
      k.box(0.12, 4.9, 0.17, std(k, 'slat', { color: '#5e3f27', roughness: 0.6 }), -9.98, 0, z);
    k.box(0.3, 5, 20, plaster, 10.2, 0, 2);
    k.box(20, 5, 0.3, plaster, 0, 0, 12.1);
    k.group(10, 2.5, 1.4, -Math.PI / 2, () => {
      k.box(3.4, 2.2, 0.07, oak, 0, -1.1, 0.05);
      k.add(
        new T.PlaneGeometry(3.25, 2.05),
        std(k, 'art', {
          roughness: 0.9,
          map: canvasTex(1024, 640, (c, w, h) => {
            c.fillStyle = '#eadcc4';
            c.fillRect(0, 0, w, h);
            [
              ['#b5492a', 330, 300, 210],
              ['#1f3f46', 620, 380, 170],
              ['#dba33c', 700, 190, 105],
            ].forEach(([f, x, y, r]) => {
              c.fillStyle = f;
              c.beginPath();
              c.arc(x, y, r, 0, 7);
              c.fill();
            });
            c.fillStyle = '#1b1613';
            c.fillRect(120, 470, 780, 14);
            c.fillRect(470, 80, 10, 500);
          }),
        }),
        0,
        0,
        0.1,
      );
    });
    // ceiling, beams, pendants
    k.box(20, 0.2, 20, plaster, 0, 4.95, 2);
    for (let z = -6.5; z < 12; z += 2.6) k.box(20, 0.34, 0.2, wal, 0, 4.62, z);
    const glow = k.mat('glow', () => {
      const m = new T.MeshBasicMaterial({ color: new T.Color('#ffd9a3').multiplyScalar(2.6) });
      m.userData.noCast = 1;
      return m;
    });
    [
      [-8, -5.2],
      [-5.6, -5.2],
      [-3.2, -5.2],
      [1.7, -5.4],
      [-3.6, 2.3],
      [-2.4, 2.3],
    ].forEach(([x, z]) => {
      k.cyl(0.006, 0.006, 2.3, steel, x, 2.5, z, 6);
      k.ball(0.15, glow, x, 2.42, z);
      k.cyl(0.045, 0.045, 0.08, std(k, 'brass', { color: '#c08a3e', metalness: 1, roughness: 0.28 }), x, 2.55, z);
    });
    [
      ['#8f5138', '#6f3a28', -5.7, -4.3, 7.6, 6.2],
      ['#33524f', '#25403e', 7.9, 1.4, 4, 4.4],
      ['#cdb48c', '#b1966c', -8, 4.6, 3.6, 4],
    ].forEach(([a, b, x, z, w, d], i) => {
      const m = std(k, 'rug' + i, { map: noiseTex(a, [b, a, '#e6c9a0'], 20 + i, 16000, 1), roughness: 1 });
      k.box(w, 0.025, d, m, x, 0, z, 0.012).userData.norefl = true;
    });
    // valley outside
    const sky = k.mat('sky', () => {
      const m = new T.MeshBasicMaterial({
        fog: false,
        map: canvasTex(2048, 1024, (c, w, h) => {
          let g = c.createLinearGradient(0, 0, 0, h * 0.72);
          g.addColorStop(0, '#7fa6bf');
          g.addColorStop(0.5, '#f0c795');
          g.addColorStop(1, '#ffdf9e');
          c.fillStyle = g;
          c.fillRect(0, 0, w, h);
          g = c.createRadialGradient(520, 520, 10, 520, 520, 620);
          g.addColorStop(0, '#fffbe8');
          g.addColorStop(0.07, '#fff3c4');
          g.addColorStop(0.3, 'rgba(255,214,140,.55)');
          g.addColorStop(1, 'rgba(255,200,120,0)');
          c.fillStyle = g;
          c.fillRect(0, 0, w, h);
          const r = rng(5);
          c.fillStyle = 'rgba(255,240,214,.55)';
          for (let i = 0; i < 16; i++) {
            c.beginPath();
            c.ellipse(r() * w, 180 + r() * 260, 90 + r() * 260, 4 + r() * 11, 0, 0, 7);
            c.fill();
          }
          [
            ['#d9a574', 610, 70, 3],
            ['#b98760', 660, 80, 4],
            ['#8b6a4c', 725, 62, 6],
            ['#5d5638', 790, 46, 9],
            ['#3b3d25', 850, 30, 14],
          ].forEach(([f, y, a, n], i) => {
            c.fillStyle = f;
            c.beginPath();
            c.moveTo(0, h);
            for (let x = 0; x <= w; x += 8)
              c.lineTo(
                x,
                y +
                  Math.sin((x / w) * 6.28 * n * 0.7 + i * 2) * a * 0.6 +
                  Math.sin((x / w) * 6.28 * n * 1.7 + i) * a * 0.35 +
                  (i > 2 ? r() * 9 : 0),
              );
            c.lineTo(w, h);
            c.fill();
          });
        }),
      });
      m.color.set('#fff4f4').multiplyScalar(1.35);
      m.userData.noCast = 1;
      return m;
    });
    k.add(new T.PlaneGeometry(76, 34), sky, 0, 4, -30);
    const sun = new T.DirectionalLight('#ffbe78', 6.2);
    sun.position.set(-9, 7.4, -17);
    sun.target.position.set(0, 0, 1);
    k.shadow(sun, 14, 4096);
    k.root.add(sun, sun.target);
    k.root.add(new T.HemisphereLight('#ffe9cf', '#7c5a40', 0.75));
    const f = new T.DirectionalLight('#cfe0f0', 0.55);
    f.position.set(3, 6, 12);
    k.root.add(f);
    this.accents = ['#a8452a', '#24504f', '#c98d2e', '#2b2f45', '#7a2f3a', '#4a5a34', '#2b2622'];
  },
  desk(k, i, kind) {
    const wal = k.mats.walnut,
      oak = k.mats.oak,
      st = k.mats.steel,
      br = k.mats.brass,
      w = kind === 'wide' ? 3.2 : kind ? 2.1 : 1.8,
      d = kind === 'wide' ? 0.95 : 0.82;
    k.box(w, 0.045, d, kind ? wal : oak, 0, 0.73, 0, 0.015);
    if (kind === 'wide') {
      k.box(w, 0.72, 0.05, wal, 0, 0.01, d / 2 - 0.05);
      for (let x = -w / 2 + 0.06; x < w / 2; x += 0.1) k.box(0.045, 0.7, 0.035, k.mats.slat, x, 0.02, d / 2 - 0.01);
      k.box(
        w + 0.1,
        0.04,
        0.34,
        std(k, 'marble', { map: noiseTex('#ece6dc', ['#cfc6b8', '#ffffff'], 8, 900, 14), roughness: 0.22 }),
        0,
        1.04,
        d / 2 - 0.1,
        0.012,
      );
      k.box(w - 0.1, 0.28, 0.04, wal, 0, 0.77, d / 2 - 0.05);
    } else
      [-1, 1].forEach((s) => {
        k.rod(V(s * (w / 2 - 0.12), 0.73, -0.3), V(s * (w / 2 - 0.04), 0, -0.36), 0.018, st);
        k.rod(V(s * (w / 2 - 0.12), 0.73, 0.3), V(s * (w / 2 - 0.04), 0, 0.36), 0.018, st);
        k.box(0.02, 0.02, 0.6, st, s * (w / 2 - 0.12), 0.7, 0);
      });
    if (!kind || kind === 'exec')
      k.box(0.42, 0.2, 0.6, kind ? wal : std(k, 'drawer', { color: '#ddd2c0', roughness: 0.7 }), w / 2 - 0.4, 0.52, 0, 0.012);
    this.monitor(k, kind === 'wide' ? 0.85 : -0.36, i);
    k.box(
      0.42,
      0.014,
      0.14,
      std(k, 'key', { color: '#d9d3c8', roughness: 0.5 }),
      kind === 'wide' ? 0.1 : 0.08,
      0.776,
      -0.22,
      0.005,
    );
    k.cyl(
      0.04,
      0.034,
      0.09,
      std(k, 'mug' + (i % 3), { color: ['#b5492a', '#f1eadd', '#33524f'][i % 3], roughness: 0.35 }),
      w / 2 - 0.22,
      0.775,
      -0.12,
      20,
    );
    for (let b = 0; b < 3; b++)
      k.box(
        0.2,
        0.03,
        0.27,
        std(k, 'bk' + b, { color: ['#8f3e22', '#e4d5b8', '#2d4a48'][b], roughness: 0.8 }),
        w / 2 - 0.3,
        0.775 + b * 0.031,
        0.18,
        0.004,
        0.1 * b,
      );
    if (i % 2) {
      k.cyl(0.07, 0.08, 0.015, br, -w / 2 + 0.2, 0.775, 0.2);
      k.rod(V(-w / 2 + 0.2, 0.78, 0.2), V(-w / 2 + 0.24, 1.16, 0.16), 0.008, br);
      k.add(new T.ConeGeometry(0.09, 0.12, 24, 1, true), br, -w / 2 + 0.28, 1.15, 0.13, 0, 0, 0.4);
    }
  },
  monitor(k, x, i) {
    const st = k.mats.steel;
    k.box(0.24, 0.012, 0.17, st, x, 0.775, 0.16, 0.005);
    k.box(0.035, 0.22, 0.03, st, x, 0.78, 0.2);
    const g = k.group(x, 1.12, 0.17, Math.PI, () => {
      k.box(0.66, 0.4, 0.025, st, 0, -0.2, 0, 0.01);
      k.add(
        new T.PlaneGeometry(0.63, 0.36),
        k.mat('scr' + (i % 3), () => {
          const m = new T.MeshBasicMaterial({
            map: screenTex('#1b2126', ['#e6b45e', '#7fb7a8', '#d8d2c6', '#c96a45'], (i % 3) + 3),
          });
          m.color.setScalar(0.9);
          m.userData.noCast = 1;
          return m;
        }),
        0,
        0,
        0.0135,
      );
    });
    g.rotation.y = Math.PI - 0.12;
  },
  chair(k, i) {
    const sh = std(k, 'shell' + (i % 3), { color: ['#c9772f', '#e6ddcf', '#3e5a57'][i % 3], roughness: 0.55 }),
      st = k.mats.steel;
    k.add(roundBox(0.5, 0.07, 0.48, 0.035), sh, 0, 0.46, 0);
    k.add(roundBox(0.48, 0.42, 0.06, 0.03), sh, 0, 0.78, -0.24, -0.16);
    k.cyl(0.022, 0.022, 0.3, st, 0, 0.14, 0);
    for (let a = 0; a < 5; a++)
      k.rod(V(0, 0.13, 0), V(Math.cos(a * 1.257) * 0.27, 0.05, Math.sin(a * 1.257) * 0.27), 0.015, st, 6);
  },
  plant(k, i) {
    const l = std(k, 'leaf' + (i % 2), animLeaf({ color: i % 2 ? '#3f5a2c' : '#4f6b34', roughness: 0.55 })),
      stem = std(k, 'stem', { color: '#5b4a2c', roughness: 0.8 });
    k.cyl(0.27, 0.2, 0.5, std(k, 'pot' + (i % 2), { color: i % 2 ? '#d9cbb4' : '#a8573a', roughness: 0.85 }), 0, 0, 0, 40);
    k.cyl(0.245, 0.245, 0.02, std(k, 'soil', { color: '#2a1c12', roughness: 1 }), 0, 0.485, 0);
    leafy(k, l, stem, i === 5 ? 44 : 30, i + 3, i === 5 ? 2.6 : 1.8, 0.62, 0.1);
    k.cyl(0.018, 0.03, i === 5 ? 1.5 : 1.1, stem, 0, 0.45, 0, 8);
  },
  globe(k) {
    const wal = k.mats.walnut,
      br = k.mats.brass;
    k.cyl(1.45, 1.5, 0.09, k.mats.steel, 0, 0, 0, 72);
    k.cyl(
      1.4,
      1.4,
      0.02,
      std(k, 'marble', { map: noiseTex('#ece6dc', ['#cfc6b8', '#ffffff'], 8, 900, 14), roughness: 0.22 }),
      0,
      0.09,
      0,
      72,
    );
    k.cyl(0.3, 0.44, 0.55, wal, 0, 0.1, 0, 48);
    k.cyl(0.06, 0.1, 0.28, br, 0, 0.65, 0);
    k.group(
      0,
      1.62,
      0,
      0,
      (g) => {
        const s = k.ball(
          0.5,
          std(k, 'earth', {
            roughness: 0.4,
            metalness: 0.1,
            map: canvasTex(1024, 512, (c, w, h) => {
              c.fillStyle = '#2d5a5c';
              c.fillRect(0, 0, w, h);
              const r = rng(3);
              c.fillStyle = '#d8b06a';
              for (let n = 0; n < 7; n++) {
                const x = r() * w,
                  y = h * (0.25 + r() * 0.5);
                for (let j = 0; j < 26; j++) {
                  c.beginPath();
                  c.arc(x + (r() - 0.5) * 170, y + (r() - 0.5) * 130, 10 + r() * 30, 0, 7);
                  c.fill();
                }
              }
              c.strokeStyle = 'rgba(255,240,210,.3)';
              for (let x = 0; x < w; x += w / 24) {
                c.beginPath();
                c.moveTo(x, 0);
                c.lineTo(x, h);
                c.stroke();
              }
              for (let y = 0; y < h; y += h / 12) {
                c.beginPath();
                c.moveTo(0, y);
                c.lineTo(w, y);
                c.stroke();
              }
            }),
          }),
          0,
          0,
          0,
          1,
          1,
          1,
          48,
        );
        const rings = [
          k.ring(0.72, 0.018, br, 0, 0, 0, 0, 0.3),
          k.ring(0.79, 0.014, br, 0, 0, 0, 1.2, 0.4),
          k.ring(0.86, 0.02, br, 0, 0, 0, 1.57, 0),
        ];
        k.ticks.push((t) => {
          s.rotation.y = t * 0.15;
          rings[0].rotation.y = t * 0.22;
          rings[1].rotation.z = t * 0.12;
        });
      },
      true,
    );
  },
  board(k) {
    k.box(4.3, 2.05, 0.06, k.mats.brass, 0, 1.55, 0.08, 0.01);
    const [map, draw] = boardTex({
      bg: '#26201b',
      ink: '#f3e8d6',
      font: 'Jost, sans-serif',
      bars: { Done: '#6fa394', Next: '#dba33c', Later: '#5a4d42', Waiting: '#5a4d42', Skipped: '#5a4d42' },
    });
    k.drawBoard = draw;
    const m = k.mat(
      'board',
      () => new T.MeshStandardMaterial({ map, emissiveMap: map, roughness: 0.8, emissive: '#ffffff', emissiveIntensity: 0.35 }),
    );
    k.add(new T.PlaneGeometry(4.2, 1.95), m, 0, 2.57, 0.125);
  },
  glass(k) {
    const g = k.mat(
        'glass',
        () =>
          new T.MeshStandardMaterial({
            color: '#e8f2ee',
            transparent: true,
            opacity: 0.1,
            roughness: 0.05,
            metalness: 0.2,
            envMapIntensity: 1.6,
            depthWrite: false,
          }),
      ),
      st = k.mats.steel;
    k.box(0.03, 3.1, 4.4, g, 4.6, 0.05, -5.8);
    k.box(4.1, 3.1, 0.03, g, 7.95, 0.05, -2.2);
    [0, 3.1].forEach((y) => {
      k.box(0.07, 0.06, 4.5, st, 4.6, y, -5.8);
      k.box(4.15, 0.06, 0.07, st, 7.95, y, -2.2);
    });
    k.box(1.35, 0.06, 0.07, st, 5.25, 3.1, -2.2);
    [-7.95, -5.8, -3.6].forEach((z) => k.box(0.05, 3.1, 0.05, st, 4.6, 0, z));
    [5.9, 7.95, 9.98].forEach((x) => k.box(0.05, 3.1, 0.05, st, x, 0, -2.2));
    k.box(0.05, 3.1, 0.05, st, 4.6, 0, -2.2);
  },
  sofa(k, i) {
    const f = std(k, 'sofa' + i, {
        map: noiseTex(i ? '#8b5a34' : '#6b7a52', i ? ['#6d4425', '#a06c42'] : ['#55633e', '#83926a'], 30 + i, 9000, 1.4),
        roughness: 0.85,
      }),
      o = k.mats.walnut;
    k.box(2.3, 0.08, 0.85, o, 0, 0.2, 0, 0.02);
    [-1, 0, 1].forEach((x) => {
      k.box(0.73, 0.2, 0.74, f, x * 0.745, 0.28, 0.03, 0.06);
      const b = k.box(0.73, 0.46, 0.18, f, x * 0.745, 0.4, -0.34, 0.07);
      b.rotation.x = -0.15;
    });
    [-1, 1].forEach((s) => {
      k.box(0.06, 0.5, 0.85, o, s * 1.16, 0.1, 0, 0.02);
      [-0.35, 0.35].forEach((z) => k.cyl(0.02, 0.014, 0.2, o, s * 1.05, 0, z, 10));
    });
    const c = k.box(0.4, 0.38, 0.13, std(k, 'cush', { color: '#c98d2e', roughness: 0.95 }), 0.8, 0.47, -0.13, 0.06);
    c.rotation.set(-0.3, 0, 0.15);
  },
  table(k) {
    k.cyl(0.5, 0.5, 0.04, k.mats.walnut, 0, 0.36, 0, 48);
    [0, 1, 2].forEach((a) =>
      k.rod(
        V(Math.cos(a * 2.1) * 0.3, 0.36, Math.sin(a * 2.1) * 0.3),
        V(Math.cos(a * 2.1) * 0.42, 0, Math.sin(a * 2.1) * 0.42),
        0.018,
        k.mats.walnut,
      ),
    );
    k.box(0.3, 0.03, 0.4, k.mats.bk1, -0.1, 0.4, 0, 0.004, 0.4);
    k.cyl(0.09, 0.05, 0.1, k.mats.mug1, 0.2, 0.4, 0.12);
  },
  shelf(k) {
    const o = k.mats.oak,
      st = k.mats.steel,
      r = rng(4);
    [-1.1, 1.1].forEach((x) => [-0.14, 0.14].forEach((z) => k.box(0.03, 2.3, 0.03, st, x, 0, z)));
    [0.15, 0.75, 1.35, 1.95].forEach((y, n) => {
      k.box(2.3, 0.035, 0.36, o, 0, y, 0, 0.008);
      if (n === 2) return; // kept free for finished projects
      let x = -1;
      while (x < 0.85) {
        if (r() < 0.2) {
          k.ball(0.1, k.mats[['brass', 'pot0', 'marble'][n % 3]], x + 0.12, y + 0.135, 0);
          x += 0.3;
        } else {
          const w = 0.03 + r() * 0.04,
            h = 0.22 + r() * 0.14;
          k.box(w, h, 0.2, k.mats['bk' + Math.floor(r() * 3)], x, y + 0.035, 0, 0.004);
          x += w + 0.006;
          if (r() < 0.1) x += 0.2;
        }
      }
    });
    [-0.72, 0, 0.72].forEach((x) => k.cyl(0.15, 0.15, 0.02, k.mats.brass, x, 1.385, 0, 32));
    k.trophies = {
      quiz: k.group(0, 1.405, 0, 0, () => this.quizGame(k), true),
      lunch: k.group(0.72, 1.405, 0, 0, () => this.lostCent(k), true),
      rooms: k.group(-0.72, 1.405, 0, 0, () => this.roomClock(k), true),
    };
  },
  // The reward for the first quest: a little quiz machine with a buzzer on top.
  quizGame(k) {
    const face = canvasTex(256, 192, (c) => {
      c.fillStyle = '#1f4f4a';
      c.fillRect(0, 0, 256, 192);
      c.fillStyle = '#f7e7c4';
      c.textAlign = 'center';
      c.font = '700 118px Jost, sans-serif';
      c.fillText('?', 128, 116);
      c.font = '700 38px Jost, sans-serif';
      c.fillText('Quiz game', 128, 168);
    });
    const screen = new T.MeshStandardMaterial({ map: face, emissiveMap: face, emissive: '#ffffff', emissiveIntensity: 0.6, roughness: 0.4 });
    k.box(0.4, 0.3, 0.2, k.mats.pot0, 0, 0, 0, 0.03);
    k.add(new T.PlaneGeometry(0.31, 0.2325), screen, 0, 0.15, 0.102);
    k.cyl(0.075, 0.085, 0.025, k.mats.brass, 0, 0.3, 0, 28);
    k.ball(0.06, k.mats.marble, 0, 0.325, 0, 1, 0.7, 1, 24);
  },
  // The reward for the third quest: a clock showing two meetings back to back.
  roomClock(k) {
    const face = canvasTex(256, 256, (c) => {
      c.fillStyle = '#f7e7c4';
      c.fillRect(0, 0, 256, 256);
      [['#1f4f4a', 10], ['#b8482a', 12]].forEach(([shade, hour]) => {
        const from = ((hour - 3) * Math.PI) / 6;
        c.fillStyle = shade;
        c.beginPath();
        c.moveTo(128, 128);
        c.arc(128, 128, 92, from, from + Math.PI / 3);
        c.fill();
      });
      c.fillStyle = '#2b1c14';
      for (let i = 0; i < 12; i++) {
        c.save();
        c.translate(128, 128);
        c.rotate((i * Math.PI) / 6);
        c.fillRect(-3, -118, 6, i % 3 ? 12 : 20);
        c.restore();
      }
      c.textAlign = 'center';
      c.font = '700 34px Jost, sans-serif';
      c.fillText('Room', 128, 188);
      c.beginPath();
      c.arc(128, 128, 9, 0, 7);
      c.fill();
    });
    k.box(0.2, 0.05, 0.13, k.mats.walnut, 0, 0, 0, 0.01);
    k.add(new T.CylinderGeometry(0.17, 0.17, 0.06, 56), k.mats.brass, 0, 0.21, 0, Math.PI / 2);
    k.add(new T.CircleGeometry(0.155, 56), new T.MeshStandardMaterial({ map: face, roughness: 0.5 }), 0, 0.21, 0.031);
    k.ring(0.162, 0.009, k.mats.brass, 0, 0.21, 0.03);
  },
  // The reward for the second quest: the cent that went missing.
  lostCent(k) {
    const face = canvasTex(256, 256, (c) => {
      c.fillStyle = '#b8683a';
      c.fillRect(0, 0, 256, 256);
      c.strokeStyle = c.fillStyle = '#f6cfa2';
      c.lineWidth = 6;
      c.beginPath();
      c.arc(128, 128, 104, 0, 7);
      c.stroke();
      c.textAlign = 'center';
      c.font = '700 120px Jost, sans-serif';
      c.fillText('1¢', 128, 158);
      c.font = '600 34px Jost, sans-serif';
      c.fillText('Lunch', 128, 200);
    });
    const copper = std(k, 'copper', { color: '#b8683a', metalness: 0.6, roughness: 0.35 });
    k.box(0.2, 0.05, 0.13, k.mats.walnut, 0, 0, 0, 0.01);
    k.add(new T.CylinderGeometry(0.17, 0.17, 0.035, 56), copper, 0, 0.21, 0, Math.PI / 2);
    k.add(new T.CircleGeometry(0.155, 56), new T.MeshStandardMaterial({ map: face, metalness: 0.25, roughness: 0.45 }), 0, 0.21, 0.0185);
    k.ring(0.162, 0.009, copper, 0, 0.21, 0.017);
  },
  person(k, p) {
    const c = this.accents[p.i],
      e = { envMapIntensity: 0.3 };
    return human(
      k,
      p,
      {
        skin: std(k, 'sk' + p.skin, { color: p.skin, roughness: 0.62, ...e }),
        hair: std(k, 'h' + p.hair, { color: p.hair, roughness: 0.7, ...e }),
        top: std(k, 't' + p.i, { color: p.player ? '#c08a3a' : c, roughness: 0.95, ...e }),
        pants: std(k, 'pants' + (p.i % 2), { color: p.i % 2 ? '#3a3430' : '#26303a', roughness: 0.95, ...e }),
        shoe: std(k, 'shoe', { color: '#3a2114', roughness: 0.45 }),
        eye: std(k, 'eye', { color: '#14100e', roughness: 0.2 }),
        lip: std(k, 'lip' + p.skin, { color: '#' + new T.Color(p.skin).multiplyScalar(0.45).getHexString(), roughness: 0.6 }),
        trim: std(k, 'collar', { color: '#efe6d6', roughness: 0.9, side: T.DoubleSide }),
      },
      { seg: 32 },
    );
  },
};
