// The soft light in the room: what comes through the glass, and what the walls, the floor, and the furniture pass on.
// office/bake/room.mjs works it out once. Here, every surface looks up its share, which costs almost nothing.
import * as T from 'three';
import { unpack } from './packed.js';

// Brightness is saved in steps of 2%. ONE stands for 1.
export const STEP = 0.03, ONE = 180;

const uniforms = Object.fromEntries(['spread', 'air', 'airFrom', 'airStep', 'airSize', 'sunWay', 'feet'].map((name) => [name, { value: null }]));
const put = (values) => Object.entries(values).forEach(([name, value]) => (uniforms[name].value = value));

const VERTEX = `attribute vec4 glow; attribute vec2 spot; varying vec3 vGlow; varying vec2 vSpot; uniform vec3 sunWay;
#ifdef FLOOR
varying vec2 vPlace;
#endif
precision highp sampler3D; uniform sampler3D air; uniform vec3 airFrom, airStep, airSize;
// Things that move have no light of their own, so they take it from the air around them.
vec3 inAir(vec3 p, vec3 n) {
  if (p.y < 0.) { p.y = -p.y; n.y = -n.y; } // in the floor's reflection
  vec3 at = clamp((p - airFrom) / airStep, vec3(0.), airSize - 1.) + .5, size = vec3(airSize.xy, airSize.z * 3.);
  vec4 way = vec4(1.15, n * .45); // softer than in reality, so faces stay readable against the windows
  return max(vec3(dot(texture(air, at / size), way), dot(texture(air, (at + vec3(0., 0., airSize.z)) / size), way), dot(texture(air, (at + vec3(0., 0., airSize.z * 2.)) / size), way)), .01);
}
`;
const FRAGMENT = `varying vec3 vGlow; varying vec2 vSpot; uniform sampler2D spread;
#ifdef FLOOR
varying vec2 vPlace; uniform vec2 feet;
#endif
`;
export const swap = (text, ...pairs) => pairs.reduce((all, [from, to]) => {
  if (!all.includes(from)) throw new Error(`Three.js changed: ${from}`);
  return all.replace(from, () => to);
}, text);
const { ShaderChunk } = T;
// The sun: look for shadows only where it can shine at all. Without mipmaps, graphics cards can really skip the rest.
ShaderChunk.shadowmap_pars_fragment = swap(ShaderChunk.shadowmap_pars_fragment, ['unpackRGBAToDepth( texture2D( depths, uv ) )', 'unpackRGBAToDepth( textureLod( depths, uv, 0. ) )']);
const SUN = swap(ShaderChunk.lights_fragment_begin,
  ['directLight.color *= ( directLight.visible && receiveShadow ) ? getShadow( directionalShadowMap', `float sunny = 0., toSun = dot( geometryNormal, directLight.direction );
#ifdef LEAF
bool facing = true;
#else
bool facing = toSun > 0.;
#endif
if ( facing && dots.a > .01 ) sunny = getShadow( directionalShadowMap`],
  ['vDirectionalShadowCoord[ i ] ) : 1.0;', `vDirectionalShadowCoord[ i ] );
directLight.color *= sunny;
#ifdef LEAF
reflectedLight.directDiffuse += directLight.color * diffuseColor.rgb * vec3( .34, .4, .12 ) * max( 0., -toSun ); // light that shines through
#endif`]);
// A leaf in the sun must not count as its own shadow, whichever side faces the sun.
const SHADE = swap(ShaderChunk.shadowmap_vertex, ['vec3 shadowWorldNormal = inverseTransformDirection( transformedNormal, viewMatrix );', `vec3 shadowWorldNormal = inverseTransformDirection( transformedNormal, viewMatrix );
#ifdef LEAF
if ( dot( shadowWorldNormal, sunWay ) < 0. ) shadowWorldNormal = -shadowWorldNormal;
#endif`]);
// Everything else: the saved light. Dark corners mirror less, too, and rough things don't mirror anything.
const REST = swap(ShaderChunk.lights_fragment_maps,
  ['iblIrradiance += getIBLIrradiance( geometryNormal );', 'iblIrradiance += soft * PI;'],
  ['radiance += getIBLRadiance( geometryViewDir, geometryNormal, material.roughness );', `#ifdef DULL
radiance += soft * envMapIntensity;
#else
radiance += getIBLRadiance( geometryViewDir, geometryNormal, material.roughness ) * min( 1., dot( soft, vec3( 1.2 ) ) );
#endif`]);

/** Let a material show the saved light. more: further changes to its shader. */
export function lit(material, more = () => {}) {
  material.onBeforeCompile = (s) => {
    Object.assign(s.uniforms, uniforms);
    s.vertexShader = swap(s.vertexShader,
      ['void main() {', `${VERTEX}void main() {`],
      ['#include <shadowmap_vertex>', SHADE],
      ['#include <fog_vertex>', `#include <fog_vertex>
        #ifdef FLOOR
        vPlace = (modelMatrix * vec4(transformed, 1.)).xz;
        #endif
        vSpot = spot;
        vGlow = glow.r + glow.g + glow.b > 0. ? glow.rgb * glow.a * glow.a * 4. : inAir((modelMatrix * vec4(transformed, 1.)).xyz, inverseTransformDirection(transformedNormal, viewMatrix));`]);
    s.fragmentShader = swap(s.fragmentShader,
      ['void main() {', `${FRAGMENT}void main() {`],
      ['#include <lights_fragment_begin>', `vec4 dots = texture2D(spread, vSpot);
        vec3 soft = vGlow * exp2(dots.rgb * ${(255 * STEP).toFixed(3)} - ${(ONE * STEP).toFixed(3)});
        #ifdef FLOOR
        vec2 away = vPlace - feet; // the player keeps some of the light from the floor
        soft *= 1. - .5 * exp(dot(away, away) * -16.) - .16 * exp(dot(away, away) * -2.5);
        #endif
        ${SUN}`],
      ['#include <lights_fragment_maps>', REST]);
    more(s);
  };
  material.customProgramCacheKey = () => `lit ${more}`;
  return material;
}

/** Tell the floor where the player stands. */
export const standAt = ({ x, z }) => uniforms.feet.value.set(x, z);

const dotPicture = (data, wide, high) => Object.assign(new T.DataTexture(data, wide, high), { minFilter: T.LinearFilter, magFilter: T.LinearFilter, needsUpdate: true });
const airPicture = (data, wide, high, deep) => Object.assign(new T.Data3DTexture(data, wide, high, deep), { type: T.HalfFloatType, minFilter: T.LinearFilter, magFilter: T.LinearFilter, needsUpdate: true });

/** Give every surface its saved light. */
export async function spreadLight(kit) {
  const still = kit.root.children.filter((mesh) => mesh.geometry?.attributes.spot), points = still.reduce((sum, mesh) => sum + mesh.geometry.attributes.spot.count, 0);
  const { head, take } = await unpack('light/room.bin.gz');
  if (head.sides !== kit.sides.length || head.points !== points) throw new Error('The furniture changed. Run: node office/bake/room.mjs');
  const { wide, high, round, air } = head, places = take(Uint16Array, head.sides * 4, 4), glows = take(Uint8Array, round * 4, 4), dots = take(Uint8Array, wide * high * 4, 4);
  const count = air.size[0] * air.size[1] * air.size[2] * 12, half = Uint16Array.from(take(Int16Array, count, 4), (v) => T.DataUtils.toHalfFloat(v / 2048));
  put({ spread: dotPicture(dots, wide, high), air: airPicture(half, air.size[0], air.size[1], air.size[2] * 3), airFrom: new T.Vector3(...air.from), airStep: new T.Vector3(...air.step), airSize: new T.Vector3(...air.size) });
  const spots = new Map();
  let next = 0;
  for (const mesh of still) {
    const { spot } = mesh.geometry.attributes, at = new Uint16Array(spot.count * 2), glow = new Uint8Array(spot.count * 4);
    for (let i = 0; i < spot.count; i++) {
      if (spot.getX(i) < 0) glow.set(glows.subarray(next, (next += 4)), i * 4);
    }
    spots.set(mesh, { spot, at });
    mesh.geometry.setAttribute('spot', new T.BufferAttribute(at, 2, true)).setAttribute('glow', new T.BufferAttribute(glow, 4, true));
  }
  kit.sides.forEach(({ mesh, from, last }, n) => {
    const { spot, at } = spots.get(mesh), { glow } = mesh.geometry.attributes, [x, y, w, h] = places.subarray(n * 4, n * 4 + 4);
    for (let i = from; i <= last; i++) {
      at.set(w ? [((x + 0.5 + spot.getX(i) * (w - 1)) / wide) * 65535 + 0.5, ((y + 0.5 + spot.getY(i) * (h - 1)) / high) * 65535 + 0.5] : [0, 0], i * 2);
      glow.array.set([255, 255, 255, w ? 128 : 40], i * 4); // nobody can see a side without a place
    }
  });
}

/** What polished things mirror: a picture of the room in all directions, taken once. first: what to draw before that. */
export async function mirrorRoom(renderer, scene, at, first) {
  const maker = new T.PMREMGenerator(renderer), cube = new T.WebGLCubeRenderTarget(256, { type: T.HalfFloatType }), camera = new T.CubeCamera(0.1, 1200, cube), clear = renderer.autoClear;
  // Start with a black picture of the same size, so the shaders are built only once.
  const black = maker.fromScene(new T.Scene());
  scene.environment = black.texture;
  renderer.setRenderTarget(cube);
  if (renderer.extensions.has('KHR_parallel_shader_compile')) await renderer.compileAsync(scene, camera); // side by side
  first();
  camera.position.copy(at);
  renderer.autoClear = true;
  camera.update(renderer, scene);
  renderer.autoClear = clear;
  scene.environment = maker.fromCubemap(cube.texture).texture;
  [maker, cube, black].forEach((used) => used.dispose());
}

put({ spread: dotPicture(new Uint8Array([ONE, ONE, ONE, 255]), 1, 1), air: airPicture(Uint16Array.from([0.4, 0, 0, 0, 0.36, 0, 0, 0, 0.3, 0, 0, 0], T.DataUtils.toHalfFloat), 1, 1, 3), airFrom: new T.Vector3(), airStep: new T.Vector3(1, 1, 1), airSize: new T.Vector3(1, 1, 1), sunWay: new T.Vector3(-9, 7.4, -18).normalize(), feet: new T.Vector2(0, 1e3) });
