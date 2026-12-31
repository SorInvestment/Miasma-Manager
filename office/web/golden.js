// The Golden hour look: late sun through tall glass, walnut, brass, and polished concrete.
import * as T from 'three';
import { V, bent, boardTex, canvasTex, cushion, rng, roundBox, screenTex } from './kit.js';
import { lit } from './light.js';
import { carpet, fabric, leaf, paint, surface } from './materials.js';
import { human } from './people.js';

const std = (k, key, o) => k.mat(key, () => ('metalness' in o || o.map ? lit(new T.MeshStandardMaterial(o)) : paint(o.color, o.roughness)));

// Floor that mirrors the room. kit.reflect carries the mirrored picture.
function mirrorFloor(k, o, r0, r1, blur) {
  k.reflect = { blur, tB: { value: null }, tR: { value: null }, uRes: { value: new T.Vector2(1, 1) } };
  return k.mat('mirror', () =>
    surface('concrete', { envMapIntensity: 0.15, order: 0.5, defines: { STANDARD: '', DULL: '', FLOOR: '' }, ...o }, (s) => {
      s.uniforms.tR = k.reflect.tR;
      s.uniforms.tB = k.reflect.tB;
      s.uniforms.uRes = k.reflect.uRes;
      s.fragmentShader =
        'uniform sampler2D tR,tB;uniform vec2 uRes;\n' +
        s.fragmentShader.replace(
          '#include <opaque_fragment>',
          `
        { vec2 su=gl_FragCoord.xy/uRes; float fr=pow(1.-clamp(dot(normal,normalize(vViewPosition)),0.,1.),2.5);
          vec2 wv=(diffuseColor.rb-vec2(.41,.25))*.006; // the stones in the concrete bend the picture a little
          vec3 rr=min(mix(texture2D(tB,su+wv).rgb,texture2D(tR,su+wv*.5).rgb,.12),vec3(5.));
          outgoingLight+=rr*mix(${r0.toFixed(3)},${r1.toFixed(3)},fr); }
        #include <opaque_fragment>`,
        );
    }),
  );
}
/** A plant: stems from the soil up, each with a leaf at its end. Every leaf has its own shade of green. */
function leafy(k, color, stem, n, seed, h = 1.5, spread = 0.55, w = 0.1, foot = 0.5) {
  const r = rng(seed), size = w / 0.1;
  for (let i = 0; i < n; i++) {
    const a = i * 2.4 + r(),
      t = (i + 1) / n,
      y0 = foot + t * h * 0.45,
      len = spread * (1.15 - t * 0.5),
      up = 0.25 + t * 0.75;
    const p0 = V(0, y0, 0),
      p1 = V(Math.cos(a) * len, y0 + len * up * 1.2, Math.sin(a) * len);
    k.rod(p0, p1, 0.007 * size, stem, 5);
    const shade = new T.Color(color).offsetHSL((r() - 0.6) * 0.05, (r() - 0.4) * 0.15, (r() - 0.4) * 0.1);
    const blade = k.add(leafGeo(w * (1 + r() * 0.7), (0.3 + r() * 0.2) * size), leaf(shade, 0.42));
    blade.position.copy(p1);
    blade.rotation.order = 'YXZ';
    blade.rotation.set(0.35 + r() * 0.6 - t * 0.5, -a + Math.PI / 2, (r() - 0.5) * 0.5);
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
const CODE = [
  ['main.py', ['from quiz import ask', 'from scores import save', '', 'def play(questions):', '    points = 0', '    for q in questions:', '        if ask(q):', '            points += 1', '    return points', '', '# Start here', 'name = input("Your name: ")', 'total = play(QUESTIONS)', 'save(name, total)']],
  ['quiz.py', ['QUESTIONS = [', '    "What does len() count?",', '    "Is 0 true or false?",', ']', '', 'def ask(question):', '    print(question)', '    answer = input("> ")', '    return check(answer)', '', 'def check(answer):', '    answer = answer.strip()', '    return answer in RIGHT', '']],
  ['test_quiz.py', ['from quiz import check', '', 'def test_right_answer():', '    assert check("items")', '', 'def test_extra_spaces():', '    assert check(" items ")', '', 'def test_wrong_answer():', '    assert not check("dog")', '', '# 3 passed', '', '']],
];

// The outlines of the continents, as pairs of longitude and latitude
const LAND = [
  [-166, 68, -156, 71, -141, 70, -125, 70, -108, 68, -95, 69, -88, 64, -94, 60, -92, 57, -82, 55, -79, 51, -79, 60, -73, 62, -65, 59, -56, 53, -60, 50, -66, 50, -61, 46, -66, 44, -70, 43, -74, 40, -76, 35, -81, 31, -80, 26, -82, 28, -84, 30, -90, 29, -97, 28, -97, 22, -94, 18, -90, 21, -87, 21, -88, 16, -83, 15, -83, 10, -79, 9, -82, 8, -86, 11, -92, 14, -97, 16, -105, 20, -109, 25, -114, 31, -112, 27, -110, 23, -115, 28, -118, 34, -124, 40, -124, 47, -130, 54, -138, 59, -150, 60, -158, 56, -164, 55, -158, 59, -165, 61, -166, 64, -161, 66],
  [-120, 72, -105, 73, -85, 74, -78, 73, -68, 67, -64, 64, -72, 64, -82, 70, -100, 70, -115, 70], [-90, 77, -75, 79, -62, 82, -75, 83, -92, 81],
  [-55, 60, -43, 60, -40, 65, -22, 70, -18, 76, -20, 81, -32, 83, -50, 82, -62, 81, -70, 77, -60, 76, -54, 70],
  [-84, 22, -75, 20, -79, 23], [-74, 20, -68, 18, -72, 18],
  [-79, 9, -72, 12, -62, 10, -52, 5, -50, 0, -44, -2, -35, -6, -37, -12, -39, -18, -42, -23, -48, -26, -53, -33, -58, -36, -62, -39, -65, -42, -66, -47, -69, -52, -72, -54, -75, -49, -73, -40, -71, -30, -70, -19, -76, -14, -81, -6, -80, 0, -77, 5],
  [-6, 36, 10, 37, 11, 33, 20, 31, 32, 31, 35, 28, 38, 20, 43, 12, 51, 12, 48, 5, 41, -2, 40, -11, 35, -20, 33, -27, 27, -34, 19, -35, 15, -27, 12, -17, 13, -8, 9, -1, 9, 4, 4, 6, -7, 4, -13, 8, -17, 15, -16, 21, -13, 28, -9, 32],
  [49, -12, 50, -16, 47, -25, 44, -24, 44, -17],
  [-9, 37, -9, 43, -2, 43, -1, 46, -5, 48, 2, 51, 5, 53, 8, 54, 8, 57, 11, 56, 10, 54, 14, 54, 20, 55, 23, 59, 30, 60, 24, 60, 21, 61, 25, 65, 22, 66, 17, 61, 19, 60, 16, 56, 13, 55, 11, 59, 6, 58, 5, 61, 13, 66, 20, 70, 28, 71, 41, 67, 44, 68, 55, 68, 68, 68, 73, 72, 80, 73, 98, 76, 105, 78, 114, 74, 130, 71, 140, 73, 160, 70, 179, 69, 179, 65, 170, 60, 163, 60, 162, 56, 157, 51, 156, 57, 163, 62, 155, 59, 142, 59, 136, 54, 141, 52, 140, 47, 135, 43, 130, 42, 129, 36, 126, 34, 126, 38, 122, 40, 118, 39, 122, 37, 119, 35, 122, 31, 120, 26, 114, 22, 108, 21, 106, 18, 109, 13, 105, 9, 100, 13, 103, 5, 104, 1, 101, 3, 98, 9, 98, 15, 94, 17, 91, 22, 87, 21, 80, 15, 80, 11, 77, 8, 73, 16, 72, 21, 67, 25, 58, 25, 51, 29, 48, 30, 52, 25, 56, 26, 59, 22, 55, 17, 44, 13, 39, 21, 35, 28, 34, 31, 36, 36, 30, 36, 27, 38, 29, 41, 35, 42, 41, 41, 38, 46, 33, 46, 28, 43, 26, 41, 23, 40, 23, 37, 21, 38, 19, 42, 13, 45, 18, 40, 16, 38, 12, 42, 8, 44, 3, 42, 0, 39, -2, 37],
  [-5, 50, 1, 51, 0, 53, -2, 55, -2, 57, -5, 58, -6, 56, -3, 54, -5, 52], [-10, 52, -6, 52, -6, 55, -9, 54], [-22, 64, -14, 65, -16, 66, -23, 66],
  [130, 32, 135, 34, 140, 36, 142, 40, 145, 43, 141, 45, 140, 41, 137, 37, 132, 35], [80, 9, 82, 7, 80, 6], [121, 25, 122, 24, 120, 22], [120, 18, 122, 17, 126, 7, 122, 8, 120, 14],
  [95, 5, 104, -2, 106, -6, 101, -3], [106, -6, 114, -7, 114, -8, 106, -7], [109, 1, 114, 5, 118, 6, 118, 1, 115, -4, 110, -3], [120, 1, 125, 1, 121, -1, 123, -5, 119, -5], [131, -1, 141, -3, 147, -6, 150, -10, 143, -9, 138, -8],
  [114, -22, 122, -18, 130, -12, 136, -12, 140, -17, 142, -11, 146, -19, 153, -26, 151, -34, 146, -39, 140, -38, 136, -34, 131, -31, 124, -33, 115, -34, 113, -26], [145, -41, 148, -41, 147, -43], [173, -35, 178, -38, 174, -41, 168, -46, 171, -42],
  [-180, -78, -150, -76, -110, -73, -75, -72, -62, -65, -58, -64, -62, -74, -30, -78, -10, -70, 40, -68, 90, -66, 140, -66, 170, -72, 180, -78, 180, -90, -180, -90],
];
const CITIES = [[-71, 42], [-122, 38], [-99, 19], [-46, -23], [0, 51], [3, 6], [31, 30], [37, -1], [77, 28], [104, 1], [116, 40], [139, 36], [151, -34]];
/** Brass land on a teal sea, with light paths between big cities. */
function worldMap(c, w, h) {
  const at = (lon, lat) => [((lon + 180) / 360) * w, ((90 - lat) / 180) * h];
  c.fillStyle = '#285255';
  c.fillRect(0, 0, w, h);
  c.lineJoin = 'round';
  for (const outline of LAND) {
    const p = Array.from({ length: outline.length / 2 }, (_, i) => at(outline[i * 2], outline[i * 2 + 1])), half = (i) => p[i % p.length].map((v, a) => (v + p[(i + 1) % p.length][a]) / 2);
    c.beginPath();
    c.moveTo(...half(0));
    p.forEach((_, i) => c.quadraticCurveTo(...p[(i + 1) % p.length], ...half(i + 1)));
    c.lineWidth = 16;
    c.strokeStyle = 'rgba(120,190,180,.16)';
    c.stroke();
    c.lineWidth = 5;
    c.strokeStyle = '#8f6a35';
    c.stroke();
    c.fillStyle = '#cfa35c';
    c.fill();
  }
  c.lineWidth = 1.5;
  c.strokeStyle = 'rgba(255,240,210,.22)';
  c.beginPath();
  for (let x = 0; x < w; x += w / 24) { c.moveTo(x, 0); c.lineTo(x, h); }
  for (let y = 0; y < h; y += h / 12) { c.moveTo(0, y); c.lineTo(w, y); }
  c.stroke();
  c.lineWidth = 3;
  c.strokeStyle = 'rgba(255,236,200,.75)';
  CITIES.slice(1).forEach((city, i) => { const a = at(...CITIES[i]), b = at(...city); c.beginPath(); c.moveTo(...a); c.quadraticCurveTo((a[0] + b[0]) / 2, Math.min(a[1], b[1]) - Math.abs(a[0] - b[0]) * 0.22, ...b); c.stroke(); });
  c.fillStyle = '#fff3d6';
  for (const city of CITIES) { c.beginPath(); c.arc(...at(...city), 8, 0, 7); c.fill(); }
}
const BOOKS = ['#8f3e22', '#e4d5b8', '#2d4a48', '#c98d2e', '#3b3f5c', '#6d2f38', '#d9cdb8', '#4a5a34', '#b5653a', '#20302f'];

export const golden = {
  post: {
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
    k.scene.fog = new T.Fog('#f0c492', 16, 60);
    const wal = k.mat('walnut', () => surface('walnut', { order: 0.2 })),
      oak = k.mat('oak', () => surface('oak')),
      plaster = k.mat('plaster', () => surface('plaster', { roughness: 0.95, order: 0.4, defines: { STANDARD: '', DULL: '' } })),
      dark = std(k, 'dark', { color: '#1c110b', roughness: 0.9 }),
      steel = std(k, 'steel', { color: '#1d1b1a', roughness: 0.42, metalness: 0.75 });
    k.mat('marble', () => surface('stone', { roughness: 0.22 }));
    std(k, 'brass', { color: '#c08a3e', metalness: 1, roughness: 0.28 });
    [['ink', '#23201e', 0.5], ['bone', '#e8e1d3', 0.55], ['paper', '#f4efe4', 0.9], ['red', '#b5492a', 0.5], ['gold', '#dba33c', 0.5], ['teal', '#2f5f5b', 0.5]].forEach(([key, color, roughness]) => std(k, key, { color, roughness }));
    k.floor(20, 20, 2.5, mirrorFloor(k, { roughness: 0.5 }, 0.13, 1.1, 1.5), 0, 0, 2).userData.norefl = true;
    // tall glazing across the whole back wall
    for (let x = -10; x <= 10.01; x += 2.5) k.box(0.09, 4.9, 0.2, steel, x, 0, -8);
    [0, 3.55, 4.8].forEach((y) => k.box(20, 0.1, 0.2, steel, 0, y, -8));
    // five walnut panels behind the board
    k.box(5.3, 4.8, 0.26, dark, 0.95, 0, -8.02);
    for (let n = 0; n < 5; n++) k.box(1.052, 4.62, 0.03, wal, -1.17 + n * 1.06, 0.1, -7.88, 0.004);
    // slatted walnut wall on the left, plaster and a large canvas on the right
    k.box(0.2, 5, 20, dark, -10.1, 0, 2);
    for (let z = -7.8; z < 12; z += 0.32) k.box(0.12, 4.82, 0.17, wal, -9.98, 0.08, z);
    k.box(0.15, 0.08, 20, dark, -9.985, 0, 2);
    k.box(0.3, 5, 20, plaster, 10.15, 0, 2);
    k.box(20, 5, 0.3, plaster, 0, 0, 12.1);
    k.box(0.03, 0.1, 14.2, wal, 9.99, 0, 4.9);
    k.box(20, 0.1, 0.03, wal, 0, 0, 11.94);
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
    k.lamps = [
      [-8, -5.2],
      [-5.6, -5.2],
      [-3.2, -5.2],
      [1.7, -5.4],
      [-3.6, 2.3],
      [-2.4, 2.3],
    ].map(([x, z]) => V(x, 2.42, z));
    this.entrance(k, glow);
    k.lamps.slice(0, 6).forEach(({ x, z }) => {
      k.cyl(0.006, 0.006, 2.3, steel, x, 2.5, z, 6);
      k.ball(0.15, glow, x, 2.42, z);
      k.cyl(0.045, 0.045, 0.08, k.mats.brass, x, 2.55, z);
    });
    // rugs with a woven border
    [
      ['#a35a3c', '#6f3524', '#e0bd8c', -5.7, -4.3, 7.6, 6.2],
      ['#3d625e', '#203a38', '#d9b36c', 7.9, 1.4, 4, 4.4],
      ['#cdb48c', '#8f6a45', '#f0e2c4', -8, 4.6, 3.6, 4],
    ].forEach(([main, edge, line, x, z, w, d]) =>
      [[edge, 0], [line, 0.14], [edge, 0.17], [main, 0.23], [line, 0.4], [main, 0.415]].forEach(([color, inset], n) => {
        k.box(w - inset * 2, 0.022 + n * 0.0012, d - inset * 2, carpet(color), x, 0, z).userData.norefl = true;
      }));
    const sun = new T.DirectionalLight('#ffbe78', 6.2);
    sun.position.set(-9, 7.4, -17);
    sun.target.position.set(0, 0, 1);
    k.shadow(sun, [-10.2, 0, -8.3], [10.2, 5.1, 3.9], 4096);
    k.root.add(sun, sun.target);
    this.accents = ['#a8452a', '#24504f', '#c98d2e', '#2b2f45', '#7a2f3a', '#4a5a34', '#2b2622'];
  },
  // The wall behind the player: a door between two lamps, a sideboard, a bench, and pictures
  entrance(k, glow) {
    const { walnut, oak, dark, steel, brass, bone, ink, paper, red, gold, teal } = k.mats, z = 11.95;
    k.box(2.3, 2.75, 0.06, dark, 0, 0, z);
    [-1, 1].forEach((s) => {
      k.box(0.07, 2.8, 0.12, walnut, s * 1.13, 0, z - 0.03, 0.006);
      k.box(1.06, 2.66, 0.05, walnut, s * 0.535, 0.02, z - 0.045, 0.004);
      k.box(0.72, 1.1, 0.012, oak, s * 0.535, 1.35, z - 0.072, 0.004);
      k.box(0.72, 0.85, 0.012, oak, s * 0.535, 0.28, z - 0.072, 0.004);
      k.rod(V(s * 0.1, 0.85, z - 0.125), V(s * 0.1, 1.45, z - 0.125), 0.013, brass, 14);
      [0.93, 1.37].forEach((y) => k.rod(V(s * 0.1, y, z - 0.125), V(s * 0.1, y, z - 0.07), 0.008, brass, 10));
      k.box(0.09, 0.3, 0.02, brass, s * 1.62, 1.72, z - 0.01, 0.004);
      k.rod(V(s * 1.62, 1.87, z - 0.02), V(s * 1.62, 1.92, z - 0.17), 0.009, brass, 10);
      k.lamps.push(k.ball(0.1, glow, s * 1.62, 2.0, z - 0.17).position.clone());
    });
    k.box(2.33, 0.07, 0.12, walnut, 0, 2.75, z - 0.03, 0.006);
    [['#3a2c22', 0], ['#5a4432', 0.06]].forEach(([color, inset], n) => (k.box(2 - inset * 2, 0.016 + n * 0.002, 1.05 - inset * 2, carpet(color), 0, 0, 11.2).userData.norefl = true));
    // sideboard
    k.group(-4.9, 0, 11.68, Math.PI, () => {
      k.box(2.4, 0.5, 0.44, walnut, 0, 0.18, 0, 0.008);
      for (let n = 0; n < 4; n++) {
        k.box(0.58, 0.44, 0.016, walnut, -0.885 + n * 0.59, 0.21, 0.226, 0.004);
        k.box(0.012, 0.12, 0.02, brass, -0.885 + n * 0.59 + (n % 2 ? -0.25 : 0.25), 0.37, 0.24);
      }
      [-1, 1].forEach((s) => [-0.15, 0.15].forEach((d) => k.rod(V(s * 1.02, 0.18, d), V(s * 1.08, 0, d * 1.2), 0.016, steel, 10)));
      let y = 0.68;
      for (const color of ['#2d4a48', '#d9cdb8', '#8f3e22']) y += this.book(k, -0.75, y, 0, 0.22, 0.034, 0.29, color, 1.4 + y * 0.3);
      k.ball(0.055, brass, -0.75, y + 0.055, 0);
      k.group(0.85, 0.68, 0, 0, () => {
        k.add(new T.LatheGeometry([[0, 0], [0.07, 0], [0.1, 0.06], [0.085, 0.16], [0.05, 0.22], [0.056, 0.25]].map((p) => new T.Vector2(...p)), 28), bone);
        leafy(k, '#6b7f45', paint('#5b4a2c', 0.8), 18, 91, 0.5, 0.26, 0.036, 0.22);
      });
      k.cyl(0.13, 0.13, 0.012, brass, 0.1, 0.68, 0.02, 32);
      [[0.06, 0.02], [0.15, -0.02], [0.12, 0.07]].forEach(([x, d], n) => k.cyl(0.026, 0.026, 0.07 + n * 0.035, bone, x, 0.692, d, 18));
    });
    // bench
    k.group(4.9, 0, 11.68, Math.PI, () => {
      k.box(2, 0.05, 0.44, oak, 0, 0.36, 0, 0.01);
      [-1, 1].forEach((s) => [-0.15, 0.15].forEach((d) => k.rod(V(s * 0.8, 0.36, d), V(s * 0.9, 0, d * 1.2), 0.016, steel, 10)));
      k.add(cushion(0.96, 0.07, 0.42, 0.03, 0.12), fabric('#3e5a57'), -0.49, 0.445, 0);
      k.add(cushion(0.96, 0.07, 0.42, 0.03, 0.12), fabric('#3e5a57'), 0.49, 0.445, 0);
      k.add(cushion(0.4, 0.12, 0.38, 0.03, 0.7), fabric('#c9772f'), -0.7, 0.65, -0.1, Math.PI / 2 - 0.35, 0, 0.1);
    });
    // Pictures in frames. Each is a few flat shapes.
    const picture = (x, y, w, h, shapes) => k.group(x, y, z - 0.01, Math.PI, () => {
      k.box(w, h, 0.03, x % 1 ? ink : oak, 0, -h / 2, 0, 0.005);
      k.box(w - 0.05, h - 0.05, 0.004, paper, 0, 0.025 - h / 2, 0.0145);
      shapes.forEach(([color, a, b, r, tall], n) => {
        const front = 0.0172 + n * 0.0006;
        if (tall) k.box(r, tall, 0.001, color, a, b, front);
        else k.add(new T.CylinderGeometry(r, r, 0.001, 40), color, a, b, front, Math.PI / 2);
      });
    });
    const sky = paint('#a9c4c4', 0.8), clay = paint('#c9772f', 0.8), sand = paint('#e2c79c', 0.8);
    picture(-5.7, 1.9, 0.6, 0.8, [[gold, 0.05, 0.12, 0.13], [teal, 0, -0.36, 0.52, 0.22], [clay, -0.1, -0.36, 0.32, 0.13]]);
    picture(-4.9, 1.9, 0.6, 0.8, [[red, -0.08, 0.1, 0.15], [ink, 0.09, 0.02, 0.1], [gold, 0, -0.26, 0.44, 0.05], [teal, 0, -0.33, 0.44, 0.04]]);
    picture(-4.1, 1.9, 0.6, 0.8, [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11].map((n) => [[teal, sand, red, gold, sky][(n * 7) % 5], ((n % 3) - 1) * 0.16, 0.24 - Math.floor(n / 3) * 0.16, 0.055]));
    picture(4.9, 1.95, 1.5, 0.9, [[sand, 0, -0.41, 1.42, 0.82], [red, 0.3, 0.12, 0.2], [clay, 0, -0.41, 1.42, 0.26], [teal, -0.35, -0.41, 0.72, 0.16], [ink, -0.3, -0.25, 0.012, 0.36], [ink, -0.12, -0.25, 0.012, 0.26]]);
  },
  // The person sits at the side of -z.
  desk(k, i, kind) {
    const { walnut: wal, oak, steel: st, marble, bone } = k.mats,
      w = kind === 'wide' ? 3.2 : kind ? 2.1 : 1.8,
      d = kind === 'wide' ? 0.95 : 0.82;
    k.box(w, 0.045, d, kind ? wal : oak, 0, 0.73, 0, 0.012);
    if (kind === 'wide') {
      k.box(w, 0.73, 0.05, wal, 0, 0, d / 2 - 0.05);
      [-1, 1].forEach((s) => k.box(0.045, 0.73, d - 0.1, wal, s * (w / 2 - 0.0225), 0, -0.03));
      // Dark boards at the foot keep the sun and the bright windows from shining through under the counter.
      k.box(w - 0.09, 0.015, 0.5, k.mats.dark, 0, 0, d / 2 - 0.325);
      k.box(w - 0.09, 0.07, 0.04, k.mats.dark, 0, 0, d / 2 - 0.1);
      k.box(0.04, 0.07, d - 0.2, k.mats.dark, w / 2 - 0.07, 0, -0.03);
      for (let x = -w / 2 + 0.06; x < w / 2; x += 0.1) k.box(0.045, 0.73, 0.035, wal, x, 0, d / 2 - 0.01);
      k.box(w + 0.1, 0.04, 0.34, marble, 0, 1.04, d / 2 - 0.1, 0.01);
      k.box(w - 0.1, 0.28, 0.04, wal, 0, 0.77, d / 2 - 0.05);
    } else {
      [-1, 1].forEach((s) => {
        k.rod(V(s * (w / 2 - 0.12), 0.73, -0.3), V(s * (w / 2 - 0.04), 0, -0.36), 0.018, st);
        k.rod(V(s * (w / 2 - 0.12), 0.73, 0.3), V(s * (w / 2 - 0.04), 0, 0.36), 0.018, st);
        k.box(0.02, 0.02, 0.6, st, s * (w / 2 - 0.12), 0.7, 0);
      });
      const x = w / 2 - 0.4, front = kind ? wal : bone;
      k.box(0.42, 0.2, 0.6, front, x, 0.52, 0, 0.008);
      k.box(0.4, 0.085, 0.012, front, x, 0.625, -0.303, 0.003);
      k.box(0.4, 0.085, 0.012, front, x, 0.53, -0.303, 0.003);
      [0.667, 0.572].forEach((y) => k.box(0.1, 0.008, 0.014, k.mats.brass, x, y, -0.314));
    }
    this.monitor(k, kind === 'wide' ? 0.85 : -0.36, i);
    this.onDesk(k, i, kind, w);
  },
  monitor(k, x, i) {
    const { steel: st, ink, gold, red } = k.mats;
    k.box(0.24, 0.012, 0.17, st, x, 0.775, 0.16, 0.005);
    k.box(0.035, 0.22, 0.03, st, x, 0.78, 0.2);
    k.rod(V(x - 0.03, 0.98, 0.215), V(x - 0.05, 0.78, 0.3), 0.004, ink, 5);
    k.rod(V(x - 0.05, 0.78, 0.3), V(x - 0.05, 0.779, 0.415), 0.004, ink, 5);
    k.rod(V(x - 0.05, 0.779, 0.415), V(x - 0.04, 0.6, 0.405), 0.004, ink, 5);
    const g = k.group(x, 1.12, 0.17, Math.PI, () => {
      k.box(0.66, 0.4, 0.018, ink, 0, -0.2, 0.004, 0.006);
      k.box(0.34, 0.22, 0.03, ink, 0, -0.13, -0.015, 0.012);
      k.add(new T.CylinderGeometry(0.02, 0.02, 0.003, 24), k.mats.brass, 0, 0.13, -0.007, Math.PI / 2);
      for (let n = 0; n < 6; n++) k.box(0.2, 0.004, 0.002, st, 0, -0.1 + n * 0.012, -0.031);
      k.add(
        new T.PlaneGeometry(0.63, 0.36),
        k.mat('scr' + (i % 3), () => {
          const [name, lines] = CODE[i % 3], m = new T.MeshBasicMaterial({ map: screenTex(lines, name, i % 3) });
          m.color.setScalar(0.95);
          m.userData.noCast = 1;
          return m;
        }),
        0,
        0,
        0.0135,
      );
      // notes stuck to the frame
      [[0.31, -0.13, gold, 0.1], [0.325, -0.05, red, -0.08]].slice(0, i % 3).forEach(([a, y, color, turn]) => (k.box(0.05, 0.05, 0.001, color, a, y, 0.0145).rotation.z = turn));
    });
    g.rotation.y = Math.PI - 0.12;
  },
  onDesk(k, i, kind, w) {
    const r = rng(i + 40), m = k.mats, top = 0.775, wide = kind === 'wide', accents = [m.red, m.gold, m.teal], own = accents[i % 3], x0 = wide ? 0.1 : 0.08;
    // keyboard, mouse, and mat
    k.box(0.44, 0.012, 0.15, i % 2 ? m.ink : m.bone, x0, top, -0.22, 0.004);
    const keys = i % 2 ? paint('#3a3634', 0.6) : m.paper;
    for (let row = 0; row < 5; row++) for (let n = 0; n < 14; n++) {
      if (row === 0 && n > 3 && n < 10) continue;
      k.box(0.0255, 0.007, 0.0235, (row === 4 && !n) || (row === 2 && n === 13) ? own : keys, x0 - 0.195 + n * 0.03, top + 0.011, -0.276 + row * 0.0278);
    }
    k.box(0.175, 0.007, 0.0235, keys, x0, top + 0.011, -0.276);
    k.box(0.22, 0.003, 0.2, fabric('#3b3733'), x0 - 0.36, top, -0.23);
    k.ball(0.03, i % 2 ? m.ink : m.bone, x0 - 0.36, top + 0.004, -0.23, 1, 0.75, 1.65, 14);
    this.mug(k, w / 2 - 0.22, top, -0.12, accents[(i + 1) % 3], r() * 5);
    // a stack of books, a notebook with a pen, and loose sheets
    let y = top;
    for (let b = 0; b < 3; b++) y += this.book(k, w / 2 - 0.3, y, 0.18, 0.2, 0.026 + r() * 0.012, 0.27, BOOKS[(i * 3 + b) % BOOKS.length], (r() - 0.5) * 0.4);
    k.box(0.15, 0.011, 0.21, own, x0 + 0.38, top, -0.2, 0.003, -0.15);
    k.box(0.008, 0.0125, 0.211, m.ink, x0 + 0.44, top, -0.209, 0, -0.15);
    k.rod(V(x0 + 0.33, top + 0.016, -0.28), V(x0 + 0.37, top + 0.016, -0.14), 0.0045, i % 2 ? m.brass : m.ink, 8);
    for (let n = 0; n < 3; n++) k.box(0.21, 0.0015, 0.297, m.paper, wide ? -0.6 : 0.16, top + n * 0.0016, 0.13, 0, 0.12 + r() * 0.3);
    k.box(0.076, 0.022, 0.076, accents[(i + 2) % 3], wide ? -0.35 : -0.02, top, -0.05 + r() * 0.03, 0, r());
    if (wide) return this.reception(k);
    // pens in a cup
    const cup = [-w / 2 + 0.14, 0.02];
    k.cyl(0.036, 0.034, 0.1, i % 2 ? m.bone : m.teal, cup[0], top, cup[1], 20);
    accents.concat(m.ink, m.brass).forEach((color, n) => k.rod(V(cup[0] + Math.cos(n * 1.3) * 0.012, top + 0.02, cup[1] + Math.sin(n * 1.3) * 0.012), V(cup[0] + Math.cos(n * 1.3) * 0.034, top + 0.15 + r() * 0.03, cup[1] + Math.sin(n * 1.3) * 0.034), 0.0038, color, 6));
    if (i % 2) {
      const x = -w / 2 + 0.2;
      k.cyl(0.07, 0.08, 0.015, m.brass, x, top, 0.2);
      k.rod(V(x, 0.78, 0.2), V(x + 0.04, 1.16, 0.16), 0.008, m.brass);
      k.add(new T.ConeGeometry(0.09, 0.12, 24, 1, true), m.brass, x + 0.08, 1.15, 0.13, 0, 0, 0.4);
    } else
      k.group(-w / 2 + 0.2, top, 0.2, i, () => {
        k.cyl(0.055, 0.042, 0.09, i % 4 ? paint('#a8573a', 0.85) : m.bone, 0, 0, 0, 24);
        k.cyl(0.049, 0.049, 0.004, paint('#2a1c12', 1), 0, 0.087, 0, 16);
        leafy(k, i % 4 ? '#5d7d3c' : '#48703f', paint('#5b4a2c', 0.8), 14, i + 60, 0.17, 0.1, 0.022, 0.07);
      });
    this.keepsake(k, i, 0.36, top, 0.28);
  },
  mug(k, x, y, z, color, turn) {
    k.cyl(0.04, 0.034, 0.09, color, x, y, z, 24);
    k.cyl(0.0355, 0.0355, 0.001, paint('#2a1710', 0.25), x, y + 0.0895, z, 24);
    k.ring(0.024, 0.0055, color, x + Math.cos(turn) * 0.04, y + 0.047, z - Math.sin(turn) * 0.04, 0, turn, 20);
  },
  /** A book lying down. Returns its height. */
  book(k, x, y, z, w, h, d, color, turn) {
    const cover = paint(color, 0.75);
    k.group(x, y, z, turn, () => {
      k.box(w, 0.003, d, cover);
      k.box(w - 0.006, h - 0.006, d - 0.012, k.mats.paper, 0.004, 0.003);
      k.box(w, 0.003, d, cover, 0, h - 0.003);
      k.box(0.004, h, d, cover, -w / 2 + 0.002);
    });
    return h;
  },
  // The secretary's counter: flowers, a bell, and cards to take along
  reception(k) {
    const { brass, bone, ink, paper, red, gold, teal } = k.mats, y = 1.08, z = 0.375, r = rng(9);
    k.group(-1.32, y, z, 0, () => {
      k.add(new T.LatheGeometry([[0, 0], [0.045, 0], [0.066, 0.05], [0.06, 0.1], [0.034, 0.16], [0.042, 0.2]].map((p) => new T.Vector2(...p)), 28), teal);
      const stem = paint('#5d7a3a', 0.7);
      for (let n = 0; n < 15; n++) {
        const a = n * 2.4, far = 0.03 + Math.sqrt(n / 15) * 0.14, top = V(Math.cos(a) * far, 0.44 - far * 0.8 + r() * 0.04, Math.sin(a) * far), color = ['#e08a4a', '#f0d9b8', '#c9553a', '#e7b85c', '#f3ebe0'][n % 5];
        k.rod(V(Math.cos(a) * 0.015, 0.16, Math.sin(a) * 0.015), top, 0.0025, stem, 5);
        k.ball(0.03, paint(color, 0.8), top.x, top.y, top.z, 1, 0.8, 1, 12);
        k.ball(0.014, paint('#7a4a22', 0.9), top.x, top.y + 0.02, top.z, 1, 0.6, 1, 8);
        if (n % 2) { const blade = k.add(leafGeo(0.02, 0.12), leaf('#5f8240', 0.5), top.x * 0.6, 0.26 + r() * 0.08, top.z * 0.6); blade.rotation.set(-0.5, -a + Math.PI / 2, 0, 'YXZ'); }
      }
    });
    k.cyl(0.045, 0.05, 0.01, ink, 0.75, y, z, 28);
    k.ball(0.04, brass, 0.75, y + 0.01, z, 1, 0.8, 1, 20);
    k.ball(0.007, brass, 0.75, y + 0.046, z, 1, 1, 1, 10);
    k.box(0.12, 0.05, 0.045, brass, 1.1, y, z);
    [paper, gold, paper, teal].forEach((color, n) => (k.box(0.1, 0.07, 0.002, color, 1.1, y + 0.008, z - 0.012 + n * 0.008).rotation.x = -0.12));
    k.box(0.3, 0.17, 0.008, ink, 0.3, y + 0.004, z, 0.003).rotation.x = -0.35;
    const sign = canvasTex(512, 280, (c) => {
      c.fillStyle = '#efe7d8';
      c.fillRect(0, 0, 512, 280);
      c.fillStyle = '#23201e';
      c.textAlign = 'center';
      c.font = '700 92px Jost, sans-serif';
      c.fillText('Welcome', 256, 136);
      c.font = '400 40px Jost, sans-serif';
      c.fillText('Ask me anything', 256, 204);
    });
    k.add(new T.PlaneGeometry(0.28, 0.153), std(k, 'sign', { map: sign, roughness: 0.8 }), 0.3, y + 0.0905, z + 0.0046, -0.35);
    k.box(0.16, 0.02, 0.05, red, 0.3, y, z - 0.05);
  },
  // Something of their own on each desk
  keepsake(k, i, x, y, z) {
    const { red, gold, teal, bone, ink, brass, steel, paper } = k.mats, tones = [red, gold, teal, bone];
    k.group(x, y, z, 0.3 - (i % 4) * 0.2 + (i === 9 ? Math.PI : 0), () => {
      if (i === 0) [[-0.05, 0, 0], [0.005, 0, 1], [0.06, 0, 2], [-0.025, 0.05, 3], [0.03, 0.05, 0], [0, 0.1, 1]].forEach(([a, b, c]) => k.box(0.048, 0.048, 0.048, tones[c], a, b, 0, 0.004, a * 3));
      else if (i === 1) {
        k.box(0.2, 0.075, 0.09, red, 0, 0, 0, 0.006);
        k.box(0.205, 0.022, 0.095, paint('#8f3620', 0.5), 0, 0.076, 0, 0.006);
        [-0.05, 0.05].forEach((a) => k.rod(V(a, 0.09, 0), V(a, 0.125, 0), 0.004, steel, 8));
        k.rod(V(-0.056, 0.125, 0), V(0.056, 0.125, 0), 0.007, ink, 10);
        k.rod(V(0.13, 0.008, 0.05), V(0.19, 0.008, -0.04), 0.008, gold, 10);
        k.rod(V(0.19, 0.008, -0.04), V(0.23, 0.008, -0.1), 0.003, steel, 8);
      } else if (i === 2) {
        k.cyl(0.03, 0.036, 0.13, bone, 0, 0.035, 0, 24);
        k.add(new T.ConeGeometry(0.0305, 0.065, 24), red, 0, 0.197, 0);
        k.cyl(0.0305, 0.031, 0.012, teal, 0, 0.12, 0, 24);
        for (let n = 0; n < 3; n++) k.group(0, 0, 0, n * 2.094, () => k.box(0.045, 0.075, 0.006, red, 0.05, 0, 0, 0.002));
        k.cyl(0.018, 0.026, 0.035, steel, 0, 0, 0, 16);
      } else if (i === 3) {
        [-1, 1].forEach((s) => (k.box(0.17, 0.13, 0.003, s > 0 ? paper : ink, 0, 0, s * 0.026).rotation.x = -s * 0.36));
        k.box(0.17, 0.026, 0.004, red, 0, 0.1, 0.012).rotation.x = -0.36;
        for (let n = 0; n < 15; n++) k.box(0.018, 0.012, 0.003, n === 8 ? gold : bone, -0.062 + (n % 5) * 0.031, 0.026 + Math.floor(n / 5) * 0.022, 0.044 - Math.floor(n / 5) * 0.0083).rotation.x = -0.36;
      } else if (i === 5) {
        for (let n = 0; n < 9; n++) k.box(0.21, 0.0028, 0.15, n % 4 ? paper : bone, 0, n * 0.003, 0, 0, (n % 3) * 0.03);
        k.ring(0.036, 0.005, brass, -0.02, 0.034, 0, Math.PI / 2, 0, 32);
        k.rod(V(0.012, 0.034, 0.018), V(0.075, 0.034, 0.05), 0.007, ink, 10);
      } else if (i === 7) {
        // Tell the duck about your bug.
        const duck = paint('#efb52e', 0.35);
        k.ball(0.04, duck, 0, 0.028, 0, 1.25, 0.75, 1, 20);
        k.ball(0.026, duck, 0.028, 0.068, 0, 1, 1, 1, 18);
        k.ball(0.012, paint('#d9662b', 0.4), 0.055, 0.064, 0, 1.2, 0.45, 1, 12);
        [-1, 1].forEach((s) => k.ball(0.004, ink, 0.046, 0.076, s * 0.013, 1, 1, 1, 8));
        k.ball(0.016, duck, -0.05, 0.045, 0, 1, 0.8, 1, 12);
      } else if (i % 2) {
        k.box(0.15, 0.19, 0.012, brass, 0, 0, 0, 0.003).rotation.x = -0.2;
        [['#a9c4c4', 0.11, 0.055], ['#e2a45c', 0.06, 0.05], ['#4f6b43', 0.02, 0.04]].forEach(([color, a, h]) => (k.box(0.125, h, 0.002, paint(color, 0.5), 0, a, 0.022 - a * 0.2).rotation.x = -0.2));
      } else
        for (let n = 0; n < 27; n++) k.box(0.0185, 0.0185, 0.0185, [red, gold, teal, paper, paint('#c9772f', 0.5), paint('#4a7a4a', 0.5)][Math.floor(rng(n * 7 + i)() * 6)], ((n % 3) - 1) * 0.0195, 0.0195 * Math.floor(n / 9), ((Math.floor(n / 3) % 3) - 1) * 0.0195, 0.002);
    });
  },
  chair(k, i) {
    const color = ['#c9772f', '#d9cfbd', '#3e5a57'][i % 3], sh = paint(new T.Color(color).multiplyScalar(0.6), 0.5), pad = fabric(color), { steel: st, ink } = k.mats;
    k.add(cushion(0.5, 0.07, 0.48, 0.034, 0.12), pad, 0, 0.462, 0);
    k.add(roundBox(0.47, 0.03, 0.45, 0.014), sh, 0, 0.42, 0);
    k.add(bent(roundBox(0.46, 0.44, 0.045, 0.022, 4), 0.55), pad, 0, 0.79, -0.245, -0.16);
    k.add(bent(roundBox(0.48, 0.46, 0.02, 0.01, 4), 0.55), sh, 0, 0.79, -0.27, -0.16);
    k.box(0.07, 0.3, 0.02, st, 0, 0.42, -0.27).rotation.x = -0.1;
    [-1, 1].forEach((s) => {
      k.rod(V(s * 0.23, 0.43, -0.06), V(s * 0.285, 0.45, -0.06), 0.011, st);
      k.rod(V(s * 0.285, 0.445, -0.06), V(s * 0.29, 0.64, -0.06), 0.011, st);
      k.box(0.055, 0.022, 0.25, ink, s * 0.29, 0.64, -0.03, 0.01);
    });
    k.cyl(0.02, 0.02, 0.3, st, 0, 0.14, 0);
    k.cyl(0.032, 0.032, 0.14, ink, 0, 0.14, 0, 20);
    for (let a = 0; a < 5; a++) {
      const x = Math.cos(a * 1.257), z = Math.sin(a * 1.257);
      k.rod(V(0, 0.13, 0), V(x * 0.27, 0.07, z * 0.27), 0.015, st, 8);
      k.ball(0.026, ink, x * 0.27, 0.028, z * 0.27, 1, 1, 1, 12);
    }
  },
  plant(k, i) {
    const stem = paint('#5b4a2c', 0.8);
    k.add(new T.LatheGeometry([[0, 0], [0.19, 0], [0.2, 0.012], [0.262, 0.47], [0.28, 0.475], [0.28, 0.5], [0.25, 0.5], [0.243, 0.44]].map((p) => new T.Vector2(...p)), 40), i % 2 ? paint('#d9cbb4', 0.8) : paint('#a8573a', 0.85));
    k.cyl(0.245, 0.245, 0.02, paint('#2a1c12', 1), 0, 0.455, 0);
    leafy(k, i % 2 ? '#4c6b30' : '#5c7a38', stem, i === 5 ? 44 : 30, i + 3, i === 5 ? 2.6 : 1.8, 0.62, 0.1);
    k.cyl(0.018, 0.03, i === 5 ? 1.5 : 1.1, stem, 0, 0.45, 0, 8);
  },
  globe(k) {
    const wal = k.mats.walnut,
      br = k.mats.brass;
    k.cyl(1.45, 1.5, 0.09, k.mats.steel, 0, 0, 0, 72);
    k.cyl(1.4, 1.4, 0.02, k.mats.marble, 0, 0.09, 0, 72);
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
            map: canvasTex(2048, 1024, worldMap),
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
        k.movers.push({ meshes: rings, center: V(0, 1.62, -1.8), radius: 0.9 });
        k.ticks.push((t) => {
          s.rotation.y = t * 0.15 - 1.3;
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
      () => lit(new T.MeshStandardMaterial({ map, emissiveMap: map, roughness: 0.8, emissive: '#ffffff', emissiveIntensity: 0.35 })),
    );
    k.add(new T.PlaneGeometry(4.2, 1.95), m, 0, 2.57, 0.125);
  },
  glass(k) {
    const g = k.mat(
        'glass',
        () =>
          lit(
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
    const f = fabric(i ? '#9a6239' : '#6f7f55'), o = k.mats.walnut;
    k.box(2.3, 0.08, 0.85, o, 0, 0.2, 0, 0.012);
    [-1, 0, 1].forEach((x) => {
      k.add(cushion(0.735, 0.17, 0.74, 0.05), f, x * 0.745, 0.375, 0.03);
      k.add(cushion(0.73, 0.17, 0.44, 0.06, 0.3), f, x * 0.745, 0.64, -0.33, Math.PI / 2 - 0.17);
    });
    [-1, 1].forEach((s) => {
      k.box(0.06, 0.5, 0.85, o, s * 1.16, 0.1, 0, 0.012);
      [-0.35, 0.35].forEach((z) => k.cyl(0.02, 0.014, 0.2, o, s * 1.05, 0, z, 10));
    });
    k.add(cushion(0.42, 0.13, 0.4, 0.03, 0.7), fabric('#c98d2e'), 0.8, 0.655, -0.17, Math.PI / 2 - 0.42, 0, 0.12);
    k.add(cushion(0.38, 0.12, 0.36, 0.03, 0.7), fabric(i ? '#2f5f5b' : '#e6dcc8'), -0.84, 0.635, -0.17, Math.PI / 2 - 0.42, 0, -0.2);
  },
  table(k) {
    const { walnut, paper, bone, brass, teal } = k.mats;
    k.cyl(0.5, 0.485, 0.035, walnut, 0, 0.365, 0, 64);
    [0, 1, 2].forEach((a) =>
      k.rod(
        V(Math.cos(a * 2.1) * 0.3, 0.37, Math.sin(a * 2.1) * 0.3),
        V(Math.cos(a * 2.1) * 0.42, 0, Math.sin(a * 2.1) * 0.42),
        0.018,
        walnut,
      ),
    );
    this.book(k, -0.14, 0.4, 0.02, 0.24, 0.028, 0.31, '#2d4a48', 0.4);
    this.book(k, -0.13, 0.428, 0.03, 0.2, 0.018, 0.26, '#d9a441', 0.15);
    k.box(0.1, 0.001, 0.03, paper, -0.11, 0.4465, 0.04, 0, 0.15);
    k.cyl(0.075, 0.06, 0.008, bone, 0.2, 0.4, 0.14, 28);
    this.mug(k, 0.2, 0.408, 0.14, bone, 0.6);
    k.add(new T.LatheGeometry([[0, 0], [0.05, 0], [0.11, 0.045], [0.12, 0.07], [0.113, 0.07], [0.1, 0.045], [0, 0.012]].map((p) => new T.Vector2(...p)), 32), brass, 0.18, 0.4, -0.22);
    [[0.15, -0.23], [0.21, -0.2], [0.19, -0.26]].forEach(([x, z], n) => k.ball(0.034, n ? paint('#c9772f', 0.6) : teal, x, 0.45, z, 1, 0.92, 1, 14));
  },
  shelf(k) {
    const { oak: o, steel: st, brass, bone, marble, paper } = k.mats, r = rng(4), pot = std(k, 'pot0', { color: '#a8573a', roughness: 0.85 });
    [-1.1, 1.1].forEach((x) => [-0.14, 0.14].forEach((z) => k.box(0.03, 2.3, 0.03, st, x, 0, z)));
    [0.15, 0.75, 1.35, 1.95].forEach((y, n) => {
      k.box(2.3, 0.035, 0.36, o, 0, y, 0, 0.006);
      if (n === 2) return; // kept free for finished projects
      let x = -1;
      while (x < 0.85) {
        const kind = r();
        if (kind < 0.07) {
          k.ball(0.1, [brass, pot, marble][n % 3], x + 0.12, y + 0.135, 0);
          x += 0.3;
        } else if (kind < 0.13) {
          k.group(x + 0.13, y + 0.035, 0, r() * 6, () => {
            k.cyl(0.06, 0.045, 0.1, n ? bone : pot, 0, 0, 0, 24);
            leafy(k, '#54753a', paint('#5b4a2c', 0.8), 16, n + 80, 0.2, 0.13, 0.026, 0.09);
          });
          x += 0.3;
        } else if (kind < 0.19) {
          let up = y + 0.035;
          for (let b = 0; b < 3; b++) up += this.book(k, x + 0.13, up, 0, 0.2, 0.03, 0.25, BOOKS[Math.floor(r() * BOOKS.length)], Math.PI / 2 + (r() - 0.5) * 0.3);
          x += 0.29;
        } else {
          const w = 0.024 + r() * 0.036, h = 0.22 + r() * 0.13, d = 0.17 + r() * 0.05, z = 0.14 - d / 2, color = BOOKS[Math.floor(r() * BOOKS.length)], light = new T.Color(color).getHSL({}).l > 0.5;
          k.box(w, h, d, paint(color, 0.7), x + w / 2, y + 0.035, z, 0.003);
          k.box(w - 0.006, 0.002, d - 0.01, paper, x + w / 2, y + 0.034 + h, z - 0.004);
          [0.14, 0.2, 0.82].slice(r() * 2).forEach((at) => k.box(w + 0.001, 0.006, 0.002, light ? k.mats.ink : k.mats.gold, x + w / 2, y + 0.035 + h * at, z + d / 2));
          x += w + 0.003;
          if (r() < 0.08) x += 0.1;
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
    const screen = lit(new T.MeshStandardMaterial({ map: face, emissiveMap: face, emissive: '#ffffff', emissiveIntensity: 0.6, roughness: 0.4 }));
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
    k.add(new T.CircleGeometry(0.155, 56), lit(new T.MeshStandardMaterial({ map: face, roughness: 0.5 })), 0, 0.21, 0.031);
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
    k.add(new T.CircleGeometry(0.155, 56), lit(new T.MeshStandardMaterial({ map: face, metalness: 0.25, roughness: 0.45 })), 0, 0.21, 0.0185);
    k.ring(0.162, 0.009, copper, 0, 0.21, 0.017);
  },
  person(k, p) {
    const dark = (color, amount) => '#' + new T.Color(color).multiplyScalar(amount).getHexString();
    return human(k, p, {
      skin: p.skin, hair: p.hair, brow: dark(p.hair, 0.7), eye: '#14100e', lip: dark(p.skin, 0.45),
      top: p.player ? '#c08a3a' : this.accents[p.i], trim: p.i % 3 === 1 ? this.accents[p.i] : '#efe6d6', accent: this.accents[(p.i + 3) % 7],
      bottoms: p.i % 2 ? '#3a3430' : '#26303a', shoes: '#4a2c1c', soles: '#e9dfce',
    });
  },
};
