// The picture of the sky: clouds, the sun, and the mountains behind the town.
import { SUN, haze, sky } from './light.mjs';
import { PI, abs, blend, clamp, cos, exp, floor, hypot, max, min, mix, noise, paint, pow, rough, sin, smooth, sqrt } from './shapes.mjs';

/** The direction for a place in the picture: 200 degrees wide, with more room near the horizon. outside.js uses the same numbers. */
const across = (u) => ((u - 0.5) * 200 * PI) / 180;
const upward = (v) => ((v < 0.7 ? mix(-7, 25, v / 0.7) : mix(25, 90, (v - 0.7) / 0.3)) * PI) / 180;

/* ---------- clouds ---------- */

const LOW = 1500, HIGH = 2300;
/** How thick the clouds are at a point, in meters. */
function cloud(x, y, z, layers = 5) {
  const h = (y - LOW) / (HIGH - LOW);
  if (h <= 0 || h >= 1) return 0;
  const field = noise(x / 5200, 1.7, z / 5200) * 0.6 + noise(x / 1900, 4.1, z / 1900) * 0.5, base = -0.13 + field * 0.8 - h * 0.4;
  if (base < -0.35) return 0;
  return clamp((base + rough(x / 640, y / 420, z / 640, layers) * 0.95) * 2.4) * smooth(0, 0.16, h);
}
/** Thin, streaky clouds high above. */
const veil = (x, z) => { const s = rough(x / 2600 + 0.4 * noise(z / 5000), z / 900, 3.3, 5); return smooth(0.02, 0.5, s + 0.22 * noise(x / 9000, z / 9000, 6)); };

/** Draws the sky from the top of the picture down. Clouds are soft, so one point in four is enough: 4 wide, 4 high. */
export function clouds({ W, H, out }) {
  const w = W / 4, line = new Float32Array((w + 1) * 3), next = new Float32Array((w + 1) * 3), c = [0, 0, 0];
  const point = (i, v, to) => {
    const a = across(i / w), e = upward(v), dx = sin(a) * cos(e), dy = sin(e), dz = -cos(a) * cos(e);
    sky(dx, max(dy, 0.004), dz, c);
    if (dy > 0.025) {
      const near = max(0, dx * SUN[0] + dy * SUN[1] + dz * SUN[2]), glow = 0.32 + 0.6 * pow(near, 6) + 2.2 * pow(near, 60);
      const high = 7000 / dy, thin = veil(dx * high, dz * high) * 0.55 * smooth(0.03, 0.22, dy);
      for (let k = 0; k < 3; k++) c[k] = mix(c[k], c[k] * 0.5 + [0.86, 0.62, 0.46][k] * (0.55 + glow), thin);
      const from = LOW / dy, to2 = min(HIGH / dy, from + 9000), n = 44, step = (to2 - from) / n;
      let clear = 1;
      const light = [0, 0, 0];
      for (let s = 0; s < n && clear > 0.02; s++) {
        const t = from + (s + 0.5) * step, x = dx * t, y = dy * t, z = dz * t, d = cloud(x, y, z);
        if (d <= 0.01) continue;
        let above = 0;
        for (let q = 1; q <= 5; q++) above += cloud(x + SUN[0] * q * 90, y + SUN[1] * q * 90, z + SUN[2] * q * 90, 3) * 90;
        const sun = exp(-above / 95) * 0.85 + exp(-above / 420) * 0.3, solid = 1 - exp((-d * min(step, 160)) / 75), h = (y - LOW) / (HIGH - LOW);
        for (let k = 0; k < 3; k++) light[k] += clear * solid * ([2.9, 1.85, 1.02][k] * sun * glow + [0.47, 0.39, 0.39][k] * (0.7 + 0.6 * h));
        clear *= 1 - solid;
      }
      // Clouds near the horizon fade into the haze.
      const show = smooth(0.025, 0.14, dy) * 0.92;
      for (let k = 0; k < 3; k++) c[k] = mix(c[k], c[k] * clear + light[k], show);
    }
    for (let k = 0; k < 3; k++) to[i * 3 + k] = c[k];
  };
  return (from, end) => {
    for (let j = from; j < end; j++) {
      for (let i = 0; i <= w; i++) { point(i, (j * 4) / H, line); point(i, ((j + 1) * 4) / H, next); }
      for (let y = 0; y < 4; y++) for (let x = 0; x < W; x++) {
        const i = floor(x / 4), a = (x % 4) / 4 + 0.125, b = y / 4 + 0.125;
        for (let k = 0; k < 3; k++) out[((H - 1 - (j * 4 + y)) * W + x) * 3 + k] = mix(mix(line[i * 3 + k], line[i * 3 + 3 + k], a), mix(next[i * 3 + k], next[i * 3 + 3 + k], a), b);
      }
    }
  };
}

/* ---------- mountains ---------- */

/** Sharp ridges with smaller ridges on their sides. */
function ridges(x, z, layers) {
  let sum = 0, size = 0.5, weight = 1;
  for (let i = 0; i < layers; i++) {
    let v = 1 - abs(noise(x, z, i * 7.7));
    v = v * v * weight;
    weight = clamp(v * 1.9);
    sum += v * size;
    size *= 0.48;
    [x, z] = [(x * 0.8 - z * 0.6) * 2.07 + 11.3, (x * 0.6 + z * 0.8) * 2.07 + 4.9];
  }
  return sum;
}
function peak(x, z, layers = 9) {
  const r = hypot(x, z), wx = x + 260 * noise(x / 1500, z / 1500, 1), wz = z + 260 * noise(x / 1500, z / 1500, 2);
  const main = exp(-(((wx - 2900) / 1500) ** 2) - ((wz + 6100) / 1500) ** 2), left = exp(-(((wx + 4300) / 1700) ** 2) - ((wz + 5400) / 1600) ** 2);
  const high = smooth(1500, 5200, r) * 620 + main * 1150 + left * 420, hills = (rough(x / 520, z / 520, 2, layers > 5 ? 5 : 3) * 0.5 + 0.5) * 85 * smooth(380, 1500, r);
  return hills + ridges(wx / 1900, wz / 1900, layers) * high - 10;
}

/** Looks along each column of the picture from the river outward, and keeps everything that rises above what is in front of it. */
export function mountains({ W, H, fine, out }) {
  const rows = H * fine, sun = [1.5, 1.02, 0.55], c = [0, 0, 0];
  const forest = paint('#39452c'), meadow = paint('#857a48'), rock = paint('#77695c'), snow = [0.86, 0.87, 0.9];
  const color = (x, y, z, r) => {
    const e = max(3, r * 0.0016), nx = peak(x - e, z) - peak(x + e, z), nz = peak(x, z - e) - peak(x, z + e), l = hypot(nx, 2 * e, nz), up = (2 * e) / l, rnd = rough(x / 90, z / 90, y / 60, 4);
    let bright = max(0, (nx * SUN[0] + 2 * e * SUN[1] + nz * SUN[2]) / l);
    for (let s = 1, t = 40; bright && s < 14; s++, t *= 1.45) if (peak(x + SUN[0] * t, z + SUN[2] * t, 5) > y + SUN[1] * t + 4) bright = 0;
    let base = blend(blend(forest, meadow, smooth(0.12, 0.34, rnd + 0.1)), rock, smooth(210, 360, y + rnd * 130 + (1 - up) * 190));
    base = blend(base, snow, smooth(420, 520, y + rnd * 110) * smooth(0.5, 0.74, up + rnd * 0.2));
    const open = 0.55 + 0.45 * up;
    for (let k = 0; k < 3; k++) c[k] = base[k] * (1 + rnd * 0.35) * (sun[k] * 2.3 * bright + [0.52, 0.55, 0.64][k] * open);
    const l2 = hypot(x, y - 1.6, z);
    return haze(c, l2, x / l2, (y - 1.6) / l2, z / l2);
  };
  return (from, to) => {
    const strip = new Float32Array(rows * 4);
    for (let i = from; i < to; i++) {
      strip.fill(0);
      for (let q = 0; q < fine; q++) {
        const a = across((i + (q + 0.5) / fine) / W), sx = sin(a), sz = -cos(a);
        let row = 0, before = -Infinity;
        for (let r = 440; r < 13500; r *= 1.0032) {
          const y = peak(sx * r, sz * r), e = (y - 1.6) / r;
          // Rows from the bottom of the picture up to this height that nothing nearer has covered
          for (; row < rows; row++) {
            const t = Math.tan(upward((row + 0.5) / rows));
            if (t > e) break;
            const back = before < t && before > -Infinity ? clamp((e - t) / (e - before || 1)) : 0, at = r * (1 - 0.0032 * back);
            color(sx * at, 1.6 + t * at, sz * at, at);
            for (let k = 0; k < 3; k++) strip[row * 4 + k] += c[k];
            strip[row * 4 + 3]++;
          }
          before = e;
        }
      }
      for (let j = 0; j < H; j++) {
        const p = ((H - 1 - j) * W + i) * 3, sum = [0, 0, 0, 0];
        for (let q = 0; q < fine; q++) for (let k = 0; k < 4; k++) sum[k] += strip[(j * fine + q) * 4 + k];
        for (let k = 0; k < 3; k++) out[p + k] = sum[k] / fine / fine + out[p + k] * (1 - sum[3] / fine / fine);
      }
    }
  };
}
