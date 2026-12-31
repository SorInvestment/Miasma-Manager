// Wood, concrete, stone, plaster, fabric, leaves, and paint. office/bake/materials.mjs makes the pictures.
import * as T from 'three';
import { lit, swap } from './light.js';

// size: what the picture shows, in meters. mean: its average color. deep: how much its relief catches the light. rough: how matt its dark and bright parts are.
const KINDS = {
  walnut: { size: [2.4, 1.2], mean: '#6a4a2f', deep: 1.1, rough: [0.62, 0.4] },
  oak: { size: [2.4, 1.2], mean: '#a9794b', deep: 1.3, rough: [0.68, 0.44] },
  concrete: { size: [2.5, 2.5], mean: '#ac9f8e' },
  stone: { size: [1.6, 1.6], mean: '#e4ded3' },
  plaster: { size: [1.6, 1.6], mean: '#e9e0d2' },
  weave: { size: [0.17, 0.17], mean: '#bdbdbd', deep: 1.6, rough: [1, 0.85] },
};
for (const kind of Object.values(KINDS)) {
  kind.map = Object.assign(new T.Texture(), { colorSpace: T.SRGBColorSpace, wrapS: T.RepeatWrapping, wrapT: T.RepeatWrapping, anisotropy: 4 });
  kind.copies = [];
  kind.relief = { value: null };
}

/**
 * A material with a picture. scale: how much larger than in reality it is shown. flat: without relief.
 * order: big things are drawn last, so nobody computes what is hidden behind the small ones.
 */
export function surface(name, { scale = 1, order = 0, flat = false, ...options } = {}, more = () => {}) {
  const { map, copies, size, mean, deep, relief } = KINDS[name], own = map.clone();
  own.repeat.set(1 / (size[0] * scale), 1 / (size[1] * scale));
  copies.push(own);
  const material = lit(new T.MeshStandardMaterial({ map: own, ...options }), deep && !flat ? raised(relief, more) : more);
  Object.assign(material.userData, { mean, order });
  return material;
}

// The relief leans each spot a little, so light from the side shows threads and grain. The soft light comes mostly from the windows, too.
const raised = (relief, more) => {
  const change = (s) => {
    s.uniforms.relief = relief;
    s.fragmentShader = `uniform sampler2D relief;\n${swap(s.fragmentShader,
      ['#include <roughnessmap_fragment>', 'vec3 bumps = texture2D(relief, vMapUv).rgb; float roughnessFactor = bumps.b;'],
      ['#include <normal_fragment_maps>', `{
        vec3 a = cross(dFdy(-vViewPosition), normal), b = cross(normal, dFdx(-vViewPosition)); vec2 u = dFdx(vMapUv), v = dFdy(vMapUv);
        vec3 t = a * u.x + b * v.x, s = a * u.y + b * v.y; vec2 lean = bumps.rg * 2. - 1.004;
        normal = normalize(normal + (t * lean.x + s * lean.y) * inversesqrt(max(max(dot(t, t), dot(s, s)), 1e-12)));
      }`],
      ['iblIrradiance += soft * PI;', 'soft *= max(.2, 1. + 1.3 * dot(normal - nonPerturbedNormal, directionalLights[0].direction)); iblIrradiance += soft * PI;'])}`;
    more(s);
  };
  change.toString = () => `raised ${more}`;
  return change;
};

/* ---------- things in one color: they all share a material, and each point carries its own color and roughness ---------- */

const ownRoughness = (s) => { s.fragmentShader = swap(s.fragmentShader, ['#include <roughnessmap_fragment>', 'float roughnessFactor = vColor.a;']); };
const shared = {
  paint: lit(new T.MeshStandardMaterial({ vertexColors: true }), ownRoughness),
  leaf: lit(new T.MeshStandardMaterial({ vertexColors: true, side: T.DoubleSide, defines: { STANDARD: '', LEAF: '' } }), ownRoughness),
  fabric: surface('weave', { vertexColors: true, defines: { STANDARD: '', DULL: '' } }),
  carpet: surface('weave', { vertexColors: true, scale: 3.2, order: 0.3, flat: true, defines: { STANDARD: '', DULL: '', FLOOR: '' } }),
};
const tinted = (name) => (color, roughness = 1) => ({ material: shared[name], tint: [...new T.Color(color).toArray(), roughness] });
export const paint = tinted('paint'), leaf = tinted('leaf'), carpet = tinted('carpet');
/** Fabric whose threads have this color on average. */
export const fabric = (color) => { const { material, tint } = tinted('fabric')(color), mean = new T.Color(KINDS.weave.mean).r; return { material, tint: [...tint.slice(0, 3).map((c) => Math.min(1, c / mean)), 1] }; };

/** Load the pictures, and work out the relief from their bright and dark parts. */
export async function loadSurfaces(renderer) {
  const loader = new T.ImageBitmapLoader(), camera = new T.OrthographicCamera(-1, 1, 1, -1, 0, 1), quad = new T.Mesh(new T.PlaneGeometry(2, 2));
  await Promise.all(Object.entries(KINDS).map(async ([name, kind]) => {
    kind.map.image = await loader.loadAsync(`materials/${name}.webp`);
    [kind.map, ...kind.copies].forEach((map) => (map.needsUpdate = true));
  }));
  for (const { map, deep, rough, relief } of Object.values(KINDS)) {
    if (!deep) continue;
    const { width, height } = map.image, target = new T.WebGLRenderTarget(width, height, { depthBuffer: false, generateMipmaps: true, minFilter: T.LinearMipmapLinearFilter, wrapS: T.RepeatWrapping, wrapT: T.RepeatWrapping, anisotropy: 4 });
    quad.material = new T.ShaderMaterial({
      uniforms: { map: { value: map }, dot1: { value: new T.Vector2(1 / width, 1 / height) }, deep: { value: deep }, rough: { value: new T.Vector2(...rough) } },
      vertexShader: 'varying vec2 at; void main() { at = uv; gl_Position = vec4(position.xy, 0., 1.); }',
      fragmentShader: `uniform sampler2D map; uniform vec2 dot1, rough; uniform float deep; varying vec2 at;
        float high(float x, float y) { return sqrt(dot(textureLod(map, at + dot1 * vec2(x, y), 0.).rgb, vec3(.3, .6, .1))); }
        void main() { gl_FragColor = vec4(vec2(high(-1., 0.) - high(1., 0.), high(0., -1.) - high(0., 1.)) * deep * .5 + .502, mix(rough.x, rough.y, smoothstep(.15, .85, high(0., 0.))), 1.); }`,
    });
    renderer.setRenderTarget(target);
    renderer.render(quad, camera);
    renderer.setRenderTarget(null);
    quad.material.dispose();
    relief.value = target.texture;
  }
}
