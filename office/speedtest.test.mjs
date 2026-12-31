import assert from "node:assert/strict";
import test from "node:test";
import { report, summarize } from "./web/speedtest.js";

const run = (light, extra = {}) => summarize({ idle: 60, alone: [10, 10], light: { speed: light, fps: 20 }, full: { speed: 5, fps: 40 }, ...extra });

test("10% slower passes and more does not", () => {
  assert.equal(run(9).fastEnough, true);
  assert.equal(run(8.8).fastEnough, false);
  assert.equal(run(9).fullLoss, 50);
});
test("30 frames per second is the limit", () => {
  assert.equal(run(9, { idle: 30 }).smooth, true);
  assert.equal(run(9, { idle: 29 }).smooth, false);
});
test("unsteady AI speed gives no verdict", () => {
  assert.equal(run(9, { alone: [10, 8] }).unclear, true);
  const text = report({ model: "m", size: "1 x 1", graphics: "g", idle: 60, alone: [10, 8], light: { speed: 9, fps: 20 }, full: { speed: 9, fps: 40 } });
  assert.match(text, /unclear/);
});
