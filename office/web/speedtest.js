const $ = (id) => document.getElementById(id);
const wait = (ms) => new Promise((done) => setTimeout(done, ms));

/** Turn raw measurements into the two checks from the spec (R12). */
export function summarize({ idle, alone, light, full }) {
  const base = (alone[0] + alone[1]) / 2;
  const loss = (speed) => Math.round((1 - speed / base) * 100);
  const drift = Math.round(Math.abs(alone[0] - alone[1]) / base * 100);
  return {
    base, drift,
    lightLoss: loss(light.speed), fullLoss: loss(full.speed),
    smooth: idle >= 30, fastEnough: loss(light.speed) <= 10,
    // If the AI's own speed moved this much, a small loss can't be told apart from noise.
    unclear: drift > 10,
  };
}

export function report({ model, size, graphics, idle, alone, light, full }) {
  const result = summarize({ idle, alone, light, full });
  const change = (loss) => (loss > 0 ? `${loss}% slower` : "no slowdown");
  return [
    `Model: ${model}`, `Graphics: ${graphics}`, `Size: ${size}`, "",
    `Office only: ${idle.toFixed(0)} frames/sec`,
    `AI only: ${result.base.toFixed(1)} tokens/sec (${alone.map((speed) => speed.toFixed(1)).join(" before, ")} after)`,
    `AI + light office: ${light.speed.toFixed(1)} tokens/sec, ${change(result.lightLoss)}, ${light.fps.toFixed(0)} frames/sec`,
    `AI + full office: ${full.speed.toFixed(1)} tokens/sec, ${change(result.fullLoss)}, ${full.fps.toFixed(0)} frames/sec`, "",
    `Smooth enough (30+ frames/sec): ${result.smooth ? "yes" : "NO"}`,
    `AI fast enough (at most 10% slower): ${result.unclear ? `unclear, the AI's own speed moved ${result.drift}%. Run it again.` : result.fastEnough ? "yes" : "NO"}`,
  ].join("\n");
}

export async function runSpeedTest({ model, drawing, setDetail, ask, worker, size, graphics }) {
  let stopped = false, hidden = document.hidden;
  const watch = () => { hidden ||= document.hidden; };
  const step = (text) => { $("step").textContent = text; };
  const check = () => {
    if (stopped) throw new Error("Test stopped.");
    if (hidden) throw new Error("The window was hidden, so the numbers would be wrong. Keep it visible and try again.");
  };
  const framesDuring = async (job) => {
    const from = drawing.frames, start = performance.now();
    const answer = await job();
    return { fps: (drawing.frames - from) / ((performance.now() - start) / 1000), answer };
  };
  const generate = async () => {
    worker.setState("Working");
    try { return (await ask("/api/speed", { model })).tokens_per_second; } finally { worker.setState("Not connected"); }
  };
  const together = async (light) => {
    drawing.paused = false;
    setDetail(light);
    const { fps, answer } = await framesDuring(generate);
    check();
    return { fps, speed: answer };
  };
  const alone = async () => {
    drawing.paused = true;
    const speed = await generate();
    check();
    return speed;
  };

  document.addEventListener("visibilitychange", watch);
  $("results").hidden = $("copy").hidden = true;
  $("done").textContent = "Stop";
  $("done").onclick = () => { stopped = true; step("Stopping after this step..."); };
  const fullSize = size();
  try {
    step("Step 1 of 6: loading the AI model. This can take a minute.");
    drawing.paused = true;
    await generate();
    check();
    step("Step 2 of 6: drawing the office with no AI.");
    drawing.paused = false;
    await wait(1000);
    const { fps: idle } = await framesDuring(() => wait(6000));
    check();
    step("Step 3 of 6: running the AI with drawing paused. The office will freeze.");
    const before = await alone();
    step("Step 4 of 6: running the AI with the light office.");
    const light = await together(true);
    step("Step 5 of 6: running the AI with the full office.");
    const full = await together(false);
    step("Step 6 of 6: running the AI alone again, to check the numbers.");
    const after = await alone();
    const text = report({ model, size: fullSize, graphics, idle, alone: [before, after], light, full });
    step("Finished.");
    $("results").textContent = text;
    $("results").hidden = $("copy").hidden = false;
    $("copy").textContent = "Copy results";
    $("copy").onclick = async () => { await navigator.clipboard.writeText(text); $("copy").textContent = "Copied"; };
  } catch (error) {
    step(error.message);
  }
  document.removeEventListener("visibilitychange", watch);
  drawing.paused = false;
  setDetail(false);
  $("done").textContent = "Close";
  $("done").onclick = () => { $("test").hidden = true; $("view").focus(); };
}
