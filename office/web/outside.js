// The view outside: a terrace, a town across the river, and the sky.
// Its light was computed once, by office/bake/view.mjs, so drawing it is cheap.
import * as T from 'three';
import { canvasTex, rng } from './kit.js';

/** Numbers are stored as the difference from the one before. */
const sum = (list, width) => {
  for (let i = width; i < list.length; i++) list[i] += list[i - width];
  return list;
};
async function shapes(url) {
  const { body } = await fetch(url);
  const data = await new Response(body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
  const length = new DataView(data).getUint32(0, true), head = JSON.parse(new TextDecoder().decode(new Uint8Array(data, 4, length)));
  let at = Math.ceil((4 + length) / 4) * 4;
  const take = (Type, count, width) => {
    const list = new Type(data, at, count);
    at += list.byteLength;
    return sum(list, width);
  };
  for (const group of head.groups) {
    group.at = take(Uint16Array, group.points * 4, 4);
    group[group.flat ? 'uv' : 'color'] = group.flat ? take(Uint16Array, group.points * 2, 2) : take(Uint8Array, group.points * 4, 4);
    group.index = take(Uint32Array, group.triangles * 3, 1);
  }
  return head;
}
async function picture(url) {
  const map = await new T.TextureLoader().loadAsync(url);
  map.colorSpace = T.SRGBColorSpace;
  map.anisotropy = 8;
  return map;
}

/* ---------- fine detail: middle gray changes nothing ---------- */

const gray = (v) => `rgb(${v},${v},${v})`;
const detail = (size, draw) => {
  const map = canvasTex(size, size, draw, { repeat: true });
  map.colorSpace = T.NoColorSpace;
  return map;
};
const DETAILS = {
  roof: [2.4, () => detail(512, (c, w) => {
    const r = rng(3), a = w / 10, b = w / 7;
    for (let y = 0; y < 7; y++) for (let x = 0; x < 10; x++) {
      const v = 112 + r() * 46, g = c.createLinearGradient(x * a, 0, (x + 1) * a, 0);
      [[0, 0.45], [0.25, 1], [0.6, 1.08], [1, 0.5]].forEach(([t, k]) => g.addColorStop(t, gray(v * k)));
      c.fillStyle = g;
      c.fillRect(x * a, y * b, a + 1, b + 1);
      c.fillStyle = 'rgba(20,20,20,.5)';
      c.fillRect(x * a, (y + 1) * b - 7, a + 1, 7);
    }
  })],
  wall: [3, () => detail(512, (c, w) => {
    const r = rng(8);
    c.fillStyle = gray(128);
    c.fillRect(0, 0, w, w);
    for (let y = 0; y < 16; y++) for (let x = 0; x < 9; x++) {
      const v = 128 + (r() - 0.5) * 60;
      c.fillStyle = `rgba(${v},${v},${v},${r() < 0.4 ? 0.9 : 0.35})`;
      c.fillRect(((x + (y % 2) / 2) * w) / 8 - w / 16 + 1.5, (y * w) / 16 + 1.5, w / 8 - 3, w / 16 - 3);
    }
  })],
  leaf: [1.5, () => detail(512, (c, w) => {
    const r = rng(12);
    c.fillStyle = gray(84);
    c.fillRect(0, 0, w, w);
    for (let i = 0; i < 2600; i++) {
      c.fillStyle = gray(70 + (i / 2600) * 90 + r() * 60);
      const x = r() * w, y = r() * w, s = 5 + r() * 8, turn = r() * 3.14;
      for (const [dx, dy] of [[0, 0], [w, 0], [-w, 0], [0, w], [0, -w]]) {
        c.beginPath();
        c.ellipse(x + dx, y + dy, s, s * 0.42, turn, 0, 7);
        c.fill();
      }
    }
  })],
};
/** Lay a detail picture flat on each surface. Its lines follow the roofs and walls. */
function spread({ at, index, lo, size }, width) {
  const uv = new Float32Array((at.length / 4) * 2), done = new Uint8Array(at.length / 4), a = new T.Vector3(), b = new T.Vector3(), c = new T.Vector3(), n = new T.Vector3();
  const read = (v, i) => v.set(...[0, 1, 2].map((k) => lo[k] + (at[i * 4 + k] / 65535) * size[k]));
  for (let i = 0; i < index.length; i += 3) {
    read(a, index[i]);
    n.crossVectors(read(b, index[i + 1]).sub(a), read(c, index[i + 2]).sub(a)).normalize();
    const flat = Math.hypot(n.x, n.z) || 1, tx = n.z / flat, tz = -n.x / flat, bx = n.y * tz, by = n.z * tx - n.x * tz, bz = -n.y * tx;
    for (let k = 0; k < 3; k++) {
      const p = index[i + k];
      if (done[p]) continue;
      done[p] = 1;
      read(a, p);
      uv[p * 2] = (a.x * tx + a.z * tz) / width;
      uv[p * 2 + 1] = (a.x * bx + a.y * by + a.z * bz) / width;
    }
  }
  return uv;
}

/* ---------- materials ---------- */

const plain = (o) => new T.MeshBasicMaterial({ fog: false, ...o });
/** Colors carry their own brightness, up to 4 times white. */
const painted = (o) => {
  const m = plain({ vertexColors: true, ...o });
  m.onBeforeCompile = (s) => (s.vertexShader = s.vertexShader.replace('#include <color_vertex>', 'vColor = vec4(color.rgb * color.a * color.a * 4., 1.);'));
  return m;
};
const paving = () => canvasTex(1024, 1024, (c, w) => {
  const r = rng(21), n = 4, a = w / n;
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
    const v = r() * 14;
    c.fillStyle = `rgb(${186 + v},${171 + v},${150 + v})`;
    c.fillRect(x * a, y * a, a, a);
  }
  for (let i = 0; i < 9000; i++) {
    c.globalAlpha = 0.04 + r() * 0.12;
    c.fillStyle = r() < 0.5 ? '#6f6252' : '#efe4d2';
    c.fillRect(r() * w, r() * w, 1 + r() * 5, 1 + r() * 2);
  }
  c.globalAlpha = 0.75;
  c.fillStyle = '#5d5245';
  for (let i = 0; i < n; i++) {
    c.fillRect(i * a - 2, 0, 4, w);
    c.fillRect(0, i * a - 2, w, 4);
  }
}, { repeat: true });

/** A river that mirrors its painted reflections in small waves, and glitters toward the sun. */
function water(map, color, calm) {
  // Two layers of random bumps. Red and green hold how steep the water is.
  const size = 256, r = rng(31), high = new Float32Array(size * size), data = new Uint8Array(size * size * 4);
  for (let i = 0; i < 90; i++) {
    const a = Math.round((r() - 0.5) * 26), b = Math.round((r() - 0.5) * 60), turn = r() * 7, much = 1 / (3 + Math.hypot(a, b));
    for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) high[y * size + x] += Math.sin(((a * x + b * y) / size) * 2 * Math.PI + turn) * much;
  }
  for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
    const i = y * size + x, sx = high[y * size + ((x + 1) % size)] - high[i], sy = high[((y + 1) % size) * size + x] - high[i];
    data.set([128 + sx * 210, 128 + sy * 210, 0, 255].map((v) => Math.min(255, Math.max(0, v))), i * 4);
  }
  const wave = new T.DataTexture(data, size, size);
  Object.assign(wave, { wrapS: T.RepeatWrapping, wrapT: T.RepeatWrapping, minFilter: T.LinearMipmapLinearFilter, magFilter: T.LinearFilter, generateMipmaps: true, anisotropy: 8, needsUpdate: true });
  const m = plain({ map, color }), time = { value: 0 };
  m.onBeforeCompile = (s) => {
    Object.assign(s.uniforms, { time, wave: { value: wave }, sun: { value: new T.Vector3(-9, 7.4, -18).normalize() } });
    s.vertexShader = s.vertexShader.replace('void main() {', 'varying vec3 at; void main() { at = (modelMatrix * vec4(position, 1.)).xyz;');
    s.fragmentShader = s.fragmentShader
      .replace('void main() {', 'varying vec3 at; uniform sampler2D wave; uniform vec3 sun; uniform float time; void main() {')
      .replace('#include <map_fragment>', `
        vec2 steep = texture2D(wave, at.xz * .05 + time * vec2(.011, .017)).xy + texture2D(wave, at.xz * .017 - time * vec2(.004, -.006)).xy - 1.;
        diffuseColor.rgb *= texture2D(map, vMapUv + steep * vec2(.006, .05)).rgb * (1. + steep.y * .35);
        vec3 seen = reflect(normalize(at - cameraPosition), normalize(vec3(steep.x * .16, 1., steep.y * .3)));
        diffuseColor.rgb += vec3(3., 2.1, 1.15) * pow(max(dot(seen, sun), 0.), 160.);`);
  };
  return { material: m, tick: () => (time.value = calm ? 0 : performance.now() / 1000) };
}

/** The sky is a picture on the inside of a wide bowl. The same numbers as in sky.mjs. */
function bowl(radius) {
  const g = new T.PlaneGeometry(1, 1, 72, 60), { position, uv } = g.attributes;
  for (let i = 0; i < position.count; i++) {
    const a = ((uv.getX(i) - 0.5) * 200 * Math.PI) / 180, v = uv.getY(i), e = ((v < 0.7 ? -7 + (32 * v) / 0.7 : 25 + (65 * (v - 0.7)) / 0.3) * Math.PI) / 180;
    position.setXYZ(i, Math.sin(a) * Math.cos(e) * radius, Math.sin(e) * radius, -Math.cos(a) * Math.cos(e) * radius);
  }
  g.computeBoundingSphere();
  return g;
}

/** Load the view. Returns a group. Only the sky shows in the floor's reflection. calm: the water stands still. */
export async function outside(calm) {
  const [{ groups, strips, bright }, ground, sky] = await Promise.all([shapes('view/shapes.bin.gz'), picture('view/ground.webp'), picture('view/sky.webp')]);
  const all = new T.Group(), river = water(ground, new T.Color(bright, bright, bright), calm), rows = Object.entries(strips), lit = new T.Color(bright, bright, bright);
  for (const group of groups) {
    const { name, lo, size, at, color, uv, index } = group, g = new T.BufferGeometry(), [where, type] = name.split(' ');
    g.setAttribute('position', new T.BufferAttribute(at, 4, true));
    g.setIndex(new T.BufferAttribute(index, 1));
    let material;
    if (uv) {
      // A strip of the ground picture
      const above = rows.slice(0, rows.findIndex(([strip]) => strip === name)).reduce((total, [, high]) => total + high, 0);
      const place = new Float32Array(uv).map((v, i) => (i % 2 ? 1 - above - (v / 65535) * strips[name] : v / 65535));
      g.setAttribute('uv', new T.BufferAttribute(place, 2));
      material = name === 'river' ? river.material : plain({ map: ground, color: lit });
      if (name === 'floor') {
        g.setAttribute('uv1', g.attributes.uv);
        g.setAttribute('uv', new T.BufferAttribute(new Float32Array(uv).map((v, i) => ((v / 65535) * size[i % 2 ? 2 : 0]) / 3.6), 2));
        ground.channel = 1;
        const light = ground.clone();
        ground.channel = 0;
        material = plain({ map: paving(), lightMap: light, lightMapIntensity: bright * Math.PI });
      }
    } else {
      g.setAttribute('color', new T.BufferAttribute(color, 4, true));
      const fine = where === 'far' && DETAILS[type];
      if (fine) g.setAttribute('uv', new T.BufferAttribute(spread(group, fine[0]), 2));
      material = painted({ side: type === 'leaf' ? T.DoubleSide : T.FrontSide, ...(fine && { map: fine[1](), color: new T.Color(2, 2, 2) }) });
    }
    const mesh = new T.Mesh(g, material);
    mesh.position.set(...lo);
    mesh.scale.set(...size);
    mesh.renderOrder = where === 'near' || name === 'floor' ? 1 : 2;
    mesh.castShadow = where === 'near';
    mesh.userData.norefl = true;
    if (name === 'river') mesh.onBeforeRender = river.tick;
    all.add(mesh);
  }
  const bowlMesh = new T.Mesh(bowl(900), plain({ map: sky, color: lit, side: T.DoubleSide, depthWrite: false }));
  bowlMesh.renderOrder = 3;
  all.add(bowlMesh);
  return all;
}
