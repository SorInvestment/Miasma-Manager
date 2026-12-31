// Run with: node --test office/quality.test.mjs
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { Quality, STEPS, tooSoon } from './web/quality.js';

const LAST = STEPS.length - 1;

/** Play for a while on a pretend computer. full(time): seconds of work for the best picture. */
function play(quality, seconds, full, tick = 1 / 60) {
  const spent = STEPS.map(() => 0);
  let time = 0, frames = 0, fast = 0, changes = 0;
  while (time < seconds) {
    const work = full(time) * STEPS[quality.step].work;
    const gap = Math.max(1, Math.ceil(work / tick - 1e-9)) * tick; // a picture waits for the screen
    time += gap;
    spent[quality.step] += gap;
    frames++;
    fast += gap < 1 / 55;
    changes += quality.frame(gap);
  }
  return { changes, share: fast / frames, step: spent.indexOf(Math.max(...spent)) };
}

test('A fast computer keeps the best picture', () => {
  assert.deepEqual(play(new Quality(), 600, () => 0.012), { changes: 0, share: 1, step: 0 });
});

test('A slower computer settles on a step that reaches 60, and rarely tries more', () => {
  const { changes, share, step } = play(new Quality(), 1200, () => 0.024);
  assert.equal(step, 2);
  assert.ok(share > 0.97, `${share} of the frames were fast`);
  assert.ok(changes <= 20, `${changes} changes in 20 minutes`);
});

test('The picture gets better again when the computer has time', () => {
  const quality = new Quality();
  play(quality, 20, () => 0.045);
  assert.ok(quality.step >= 3);
  play(quality, 90, () => 0.01);
  assert.equal(quality.step, 0);
});

test('One long hiccup changes nothing', () => {
  const quality = new Quality();
  for (let i = 0; i < 600; i++) assert.equal(quality.frame(i === 300 ? 0.45 : 1 / 60), false);
});

test('A very slow computer gets the lightest picture within seconds', () => {
  const quality = new Quality();
  let time = 0;
  while (quality.step < LAST && time < 60) {
    const gap = 0.4 * STEPS[quality.step].work;
    quality.frame(gap);
    time += gap;
  }
  assert.ok(time < 6, `${time} seconds`);
});

test('A 50 Hz screen is not a slow computer', () => {
  assert.equal(play(new Quality(0, 1 / 50), 300, () => 0.01, 1 / 50).changes, 0);
});

test('It starts where the last visit ended, and a broken saved step does no harm', () => {
  assert.equal(new Quality(3).step, 3);
  assert.equal(new Quality(99).step, LAST);
  assert.equal(new Quality(-1).step, 0);
});

test('Fast screens skip frames, but never drop below 60', () => {
  for (const hertz of [60, 75, 90, 100, 120, 144, 165, 240]) {
    let ticks = 1;
    while (tooSoon(ticks / hertz)) ticks++;
    assert.ok(hertz / ticks >= 60 && hertz / ticks <= 100, `${hertz} Hz draws ${hertz / ticks}`);
  }
});
