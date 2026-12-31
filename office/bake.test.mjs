// Run with: node --test office/bake.test.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { gunzipSync } from 'node:zlib';
import { random } from './bake/shapes.mjs';
import { buildTree, tracer } from './bake/trace.mjs';
import { recipe } from './bake/view.mjs';

test('A ray finds the same triangle as a search through all of them', () => {
  const r = random(7), at = new Float32Array(300 * 9), index = Uint32Array.from({ length: 900 }, (_, i) => i);
  for (let t = 0; t < 300; t++) {
    const middle = [r() * 10, r() * 10, r() * 10];
    for (let i = 0; i < 9; i++) at[t * 9 + i] = middle[i % 3] + r() * 2 - 1;
  }
  const { trace, hit } = tracer(buildTree(at, index)), corner = (t, k) => [...at.subarray(t * 9 + k * 3, t * 9 + k * 3 + 3)];
  const minus = (a, b) => a.map((v, i) => v - b[i]), dot = (a, b) => a.reduce((sum, v, i) => sum + v * b[i], 0);
  const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  let hits = 0;
  for (let n = 0; n < 300; n++) {
    const from = [r() * 10, r() * 10, r() * 10], way = [r() - 0.5, r() - 0.5, r() - 0.5], long = Math.hypot(...way), to = way.map((v) => v / long);
    let near = 50, which = -1;
    for (let t = 0; t < 300; t++) {
      const a = corner(t, 0), b = minus(corner(t, 1), a), c = minus(corner(t, 2), a), p = cross(to, c), d = dot(b, p), s = minus(from, a), q = cross(s, b);
      const u = dot(s, p) / d, v = dot(to, q) / d, far = dot(c, q) / d;
      if (u >= 0 && v >= 0 && u + v <= 1 && far > 1e-4 && far < near) [near, which] = [far, t];
    }
    assert.equal(trace(...from, ...to, 50), which >= 0);
    assert.equal(trace(...from, ...to, 50, true), which >= 0);
    if (which < 0) continue;
    trace(...from, ...to, 50);
    assert.equal(hit.triangle, which);
    assert.ok(Math.abs(hit.t - near) < 1e-3);
    hits++;
  }
  assert.ok(hits > 50, `only ${hits} rays hit something`);
});

const headOf = (file) => {
  const data = gunzipSync(readFileSync(new URL(file, import.meta.url)));
  return JSON.parse(data.subarray(4, 4 + data.readUInt32LE(0)));
};

test('The saved view was made by these files', () => {
  const { recipe: made, quick } = headOf('web/view/shapes.bin.gz');
  assert.equal(made, recipe(), 'the files in office/bake changed: run node office/bake/view.mjs');
  assert.equal(quick, false, 'this is only the rough version: run node office/bake/view.mjs');
});

test('The saved light fits the furniture', async () => {
  const { office } = await import('./bake/office.mjs'), light = await import('./bake/room.mjs');
  const { recipe: made, quick } = headOf('web/light/room.bin.gz');
  assert.equal(made, light.recipe(await office()), 'the furniture or its colors changed: run node office/bake/room.mjs');
  assert.equal(quick, false, 'this is only the rough version: run node office/bake/room.mjs');
});
