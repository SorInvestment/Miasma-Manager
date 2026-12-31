// The sun, the sky, the haze, and light that bounces between surfaces.
import { GLOW, LEAF, PI, WATER, abs, cos, exp, hypot, max, min, noise, pow, sin, sqrt } from './shapes.mjs';
import { tracer } from './trace.mjs';

const unit = (v) => { const l = hypot(...v); return v.map((x) => x / l); };
/** The direction of the sun, the same as in golden.js. */
export const SUN = unit([-9, 7.4, -18]);
const SUNLIGHT = [3.7, 2.36, 1.14];

/** Light from the sky in a direction, without clouds. Writes red, green, and blue to out. */
export function sky(x, y, z, out) {
  const near = x * SUN[0] + y * SUN[1] + z * SUN[2], up = max(0, y), low = exp(-up * 9), mid = exp(-up * 2.6);
  const front = max(0, near), wide = pow(front, 5), halo = pow(front, 48), core = pow(front, 1400), away = 1 - 0.45 * max(0, -near);
  out[0] = 0.16 + 0.38 * mid + (0.55 * away + 0.12) * low + 0.44 * wide + 0.95 * halo + 9 * core;
  out[1] = 0.27 + 0.25 * mid + (0.3 * away + 0.06) * low + 0.27 * wide + 0.64 * halo + 7.6 * core;
  out[2] = 0.46 + 0.08 * mid + 0.05 * low + 0.07 * wide + 0.3 * halo + 5 * core;
  return out;
}

const far = [0, 0, 0], AIR = [0.46, 0.42, 0.44], VALLEY = -5, LAYER = 22;
/** Mix a color with what lies between it and the window: thin blue air, and golden haze that fills only the valley. */
export function haze(color, distance, dx, dy, dz) {
  const a = 1.62 - VALLEY, b = max(0.1, a + dy * distance), thick = abs(b - a) < 0.5 ? exp(-a / LAYER) : ((exp(-a / LAYER) - exp(-b / LAYER)) * LAYER) / (b - a);
  const clear = exp(-distance / 14000), seen = exp((-distance * thick) / 300), flat = 1 / (hypot(dx, dz) || 1);
  sky(dx * flat, 0.02, dz * flat, far);
  for (let i = 0; i < 3; i++) color[i] = (color[i] * clear + AIR[i] * (1 - clear)) * seen + far[i] * (1 - seen);
  return color;
}

/** scene: { at, facing, color, kind, index, tree }. All light is measured as what a white surface would send back. */
export function lighter({ at, facing, color, kind, index, tree }, random) {
  const { trace, hit } = tracer(tree);
  const read = (list, a, b, c, u, v, out) => { for (let i = 0; i < 3; i++) out[i] = list[a * 3 + i] * (1 - u - v) + list[b * 3 + i] * u + list[c * 3 + i] * v; return out; };

  /** The sun as seen from a point, with slightly soft shadow edges. */
  function sunAt(x, y, z, [nx, ny, nz], type) {
    const a = random() * 2 * PI, r = sqrt(random()) * 0.012, dx = SUN[0] + cos(a) * r, dy = SUN[1] + sin(a) * r, dz = SUN[2] - (cos(a) * r * SUN[0] + sin(a) * r * SUN[1]) / SUN[2];
    const facingSun = nx * SUN[0] + ny * SUN[1] + nz * SUN[2];
    if (type !== LEAF) return facingSun > 0 && !trace(x + nx * 0.01, y + ny * 0.01, z + nz * 0.01, dx, dy, dz, 900, true) ? facingSun : 0;
    // Leaves let light through. How much depends on how far the light travels inside the tree.
    let far = 0, px = x - nx * 0.03, py = y - ny * 0.03, pz = z - nz * 0.03;
    for (let i = 0; i < 6; i++) {
      if (!trace(px, py, pz, dx, dy, dz, 900)) return exp(-far * 1.7) * (0.22 + 0.5 * max(0, facingSun)) + 0.04;
      if (kind[index[hit.triangle * 3]] !== LEAF) return 0.02;
      const step = hit.t + 0.02;
      if (i % 2 === 0) far += step;
      px += dx * step; py += dy * step; pz += dz * step;
    }
    return 0.03;
  }

  /** What a ray sees. bounces: how often light may still bounce. */
  function look(ox, oy, oz, dx, dy, dz, bounces, out, hazy = 0) {
    if (!trace(ox, oy, oz, dx, dy, dz, 5000)) return sky(dx, max(dy, 0.01), dz, out);
    const { t, triangle, u, v } = hit, a = index[triangle * 3], b = index[triangle * 3 + 1], c = index[triangle * 3 + 2], type = kind[a];
    read(color, a, b, c, u, v, out);
    if (type === GLOW) return out;
    const n = read(facing, a, b, c, u, v, [0, 0, 0]), l = hypot(n[0], n[1], n[2]) || 1, side = type !== LEAF && n[0] * dx + n[1] * dy + n[2] * dz > 0 ? -1 / l : 1 / l;
    n[0] *= side; n[1] *= side; n[2] *= side;
    const x = ox + dx * t, y = oy + dy * t, z = oz + dz * t, light = [0, 0, 0];
    if (type === WATER) return water(x, y, z, dx, dy, dz, t, bounces, out);
    gather(x, y, z, n, type, bounces, light);
    for (let i = 0; i < 3; i++) out[i] *= light[i];
    return out;
  }

  /** Light that arrives at a point: the sun, and one random direction for everything else. */
  function gather(x, y, z, n, type, bounces, light) {
    const sun = sunAt(x, y, z, n, type);
    if (bounces > 0) {
      const a = random() * 2 * PI, up = random() * 2 - 1, r = sqrt(1 - up * up);
      let dx = n[0] + cos(a) * r, dy = n[1] + up, dz = n[2] + sin(a) * r;
      const l = hypot(dx, dy, dz) || 1;
      dx /= l; dy /= l; dz /= l;
      look(x + n[0] * 0.02, y + n[1] * 0.02, z + n[2] * 0.02, dx, dy, dz, bounces - 1, light);
    } else { light[0] = 0.34; light[1] = 0.33; light[2] = 0.32; }
    for (let i = 0; i < 3; i++) light[i] += sun * SUNLIGHT[i];
  }

  /** Small waves mirror the sky and the town. */
  function water(x, y, z, dx, dy, dz, distance, bounces, out) {
    const w = 0.05 / (1 + distance * 0.004), nx = noise(x * 0.9, z * 2.2, 3) * w + noise(x * 3.1, z * 7, 5) * w * 0.6, nz = noise(x * 1.1, z * 2.6, 9) * w * 1.4 + noise(x * 3.7, z * 8, 2) * w * 0.8, k = 1 / hypot(nx, 1, nz);
    const dot = (dx * nx + dy + dz * nz) * k, rx = dx - 2 * dot * nx * k, ry = max(0.01, dy - 2 * dot * k), rz = dz - 2 * dot * nz * k, l = hypot(rx, ry, rz), mirror = 0.03 + 0.97 * pow(1 - min(1, max(0, -dot)), 5), seen = [0, 0, 0];
    if (bounces > 0) look(x, y + 0.02, z, rx / l, ry / l, rz / l, bounces - 1, seen); else sky(rx / l, ry / l, rz / l, seen);
    for (let i = 0; i < 3; i++) out[i] = [0.035, 0.06, 0.05][i] * (1 - mirror) + min(seen[i], 4) * mirror;
    return out;
  }

  return { trace, hit, look, gather };
}
