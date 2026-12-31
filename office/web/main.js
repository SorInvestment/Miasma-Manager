import * as THREE from "three";
import { SIZE, DESKS, buildWorld } from "./world.js";
import { Person, STAFF, makeAgent } from "./people.js";
import { runSpeedTest } from "./speedtest.js";

const $ = (id) => document.getElementById(id);
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const canvas = $("view");

let renderer;
try {
  renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
} catch (error) {
  $("problem").textContent = "This browser could not start 3D graphics. Try Chrome or Edge, and check that hardware acceleration is on.";
  $("problem").hidden = false;
  throw error;
}
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(50, 1, 0.1, 100);
const world = buildWorld(scene);
const player = new Person({ at: [1.6, 7], shirt: "#ffc93c", look: 5, turn: Math.PI, state: "" });
const staff = STAFF.map((details) => new Person(details));
const agents = [];
scene.add(player.group, ...staff.map((person) => person.group));

function addAgent() {
  if (agents.length === DESKS.length) return;
  const agent = makeAgent(agents.length);
  agents.push(agent);
  scene.add(agent.group);
  showTeam();
}

// Furniture never moves, so its shadows are drawn once.
renderer.shadowMap.autoUpdate = false;
renderer.shadowMap.needsUpdate = true;

const keys = new Set();
const view = { turn: 0, tilt: 0.42, distance: 8.5 };
const focus = new THREE.Vector3(1.6, 1.3, 7);
const drawing = { paused: false, light: false, frames: 0 };
let near = null, reach = 1;

function setDetail(light) {
  drawing.light = light;
  renderer.setPixelRatio(light ? 0.75 : Math.min(devicePixelRatio, 1.5));
  resize();
}

function resize() {
  renderer.setSize(innerWidth, innerHeight, false);
  camera.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix();
}

const isBlocked = (x, z, r = 0.32) =>
  Math.abs(x) > SIZE.x - r || Math.abs(z) > SIZE.z - r ||
  world.blocks.some((b) => x > b.x0 - r && x < b.x1 + r && z > b.z0 - r && z < b.z1 + r) ||
  staff.some(({ group }) => Math.hypot(group.position.x - x, group.position.z - z) < r + 0.3);

function walk(seconds) {
  const down = (...names) => names.some((name) => keys.has(name));
  const side = down("KeyD", "ArrowRight") - down("KeyA", "ArrowLeft");
  const ahead = down("KeyW", "ArrowUp") - down("KeyS", "ArrowDown");
  if (!side && !ahead) return 0;
  const speed = down("ShiftLeft", "ShiftRight") ? 6.5 : 3.6;
  const heading = view.turn + Math.atan2(side, -ahead);
  const step = speed * seconds;
  const { position, rotation } = player.group;
  const x = position.x + Math.sin(heading) * step, z = position.z + Math.cos(heading) * step;
  if (!isBlocked(x, position.z)) position.x = x;
  if (!isBlocked(position.x, z)) position.z = z;
  const turn = Math.atan2(Math.sin(heading - rotation.y), Math.cos(heading - rotation.y));
  rotation.y += turn * Math.min(1, seconds * 14);
  return speed;
}

function findNear() {
  const { x, z } = player.group.position;
  const spots = [...staff, ...agents].map((person) => ({ person, x: person.group.position.x, z: person.group.position.z + 0.8, reach: 1.9 }));
  spots.push({ computer: true, x: 10.3, z: -5.6, reach: 1.8 });
  near = spots.map((spot) => ({ ...spot, gap: Math.hypot(spot.x - x, spot.z - z) })).filter((spot) => spot.gap < spot.reach).sort((a, b) => a.gap - b.gap)[0] ?? null;
  const text = near && (near.computer ? "Press E to use your computer" : `Press E to talk to ${near.person.name.startsWith("Agent") ? "" : "the "}${near.person.name}`);
  const prompt = $("prompt");
  prompt.hidden = !text || !$("talk").hidden || !$("test").hidden;
  if (text && prompt.textContent !== text) prompt.textContent = text;
}

let last = 0, clock = 0;
function frame(now) {
  requestAnimationFrame(frame);
  if (drawing.paused || !$("computer").hidden) { last = now; return; }
  if (drawing.light && now - last < 48) return;
  const seconds = Math.min((now - last) / 1000, 0.1);
  last = now;
  clock += seconds;
  const speed = $("talk").hidden ? walk(seconds) : 0;
  player.animate(clock, speed);
  for (const person of [...staff, ...agents]) person.animate(calm || drawing.light ? 0 : clock);
  if (!calm && !drawing.light) world.animate(clock);
  focus.lerp(new THREE.Vector3(player.group.position.x, 1.3, player.group.position.z), calm ? 1 : Math.min(1, seconds * 8));
  // Inside the player's office, move in closer and hide any glass wall in front of the camera.
  const inside = player.group.position.x > 6.6 && player.group.position.z < -0.3;
  reach += ((inside ? 0.7 : 1) - reach) * (calm ? 1 : Math.min(1, seconds * 5));
  const distance = view.distance * reach, flat = Math.cos(view.tilt) * distance;
  camera.position.set(focus.x + Math.sin(view.turn) * flat, focus.y + Math.sin(view.tilt) * distance, focus.z + Math.cos(view.turn) * flat);
  camera.lookAt(focus);
  world.sideWall.visible = !(inside && camera.position.x < 6.7);
  world.frontWall.visible = !(inside && camera.position.z > -0.35);
  findNear();
  renderer.render(scene, camera);
  drawing.frames++;
}

let counted = 0, countedAt = 0;
setInterval(() => {
  const now = performance.now(), frames = drawing.frames - counted, seconds = (now - countedAt) / 1000;
  counted = drawing.frames; countedAt = now;
  $("fps").textContent = frames ? `${Math.round(frames / seconds)} frames/sec` : "Drawing paused";
}, 1000);

function talkTo(person) {
  $("who").textContent = person.name;
  $("job").textContent = person.job;
  $("says").textContent = person.says;
  $("talk").hidden = false;
  $("leave").focus();
}

function showTeam() {
  $("team").replaceChildren(...[...staff, ...agents].map((person) => {
    const row = document.createElement("li"), dot = document.createElement("i"), name = document.createElement("b"), job = document.createElement("span"), state = document.createElement("span");
    dot.style.background = person.shirt;
    name.textContent = person.name; job.textContent = person.job; state.textContent = person.state; state.style.flex = "none";
    row.append(dot, name, job, state);
    return row;
  }));
  $("hire").disabled = agents.length === DESKS.length;
  $("hire").textContent = $("hire").disabled ? "All 7 desks are full" : `Add an agent (${agents.length} of 7 desks)`;
}

async function ask(path, body = {}) {
  const response = await fetch(path, { method: "POST", headers: { "X-Token": location.hash.slice(1) }, body: JSON.stringify(body) });
  const answer = await response.json();
  if (!response.ok) throw new Error(answer.error);
  return answer;
}

async function openComputer() {
  if (!$("test").hidden) return;
  keys.clear();
  $("talk").hidden = true;
  $("prompt").hidden = true;
  showTeam();
  $("computer").hidden = false;
  $("shut").focus({ preventScroll: true });
  const menu = $("model");
  try {
    const { models } = await ask("/api/models");
    const chosen = menu.value || "qwen3.5:4b";
    menu.replaceChildren(...models.map((name) => new Option(name, name, false, name === chosen)));
    if (!models.length) menu.add(new Option("No models downloaded", ""));
  } catch (error) {
    menu.replaceChildren(new Option(error.message, ""));
  }
  $("start").disabled = !menu.value;
}

function closeAll() {
  $("computer").hidden = $("talk").hidden = true;
  canvas.focus();
}

addEventListener("keydown", (event) => {
  if (event.ctrlKey || event.metaKey || event.altKey) return;
  if (event.code === "Escape") closeAll();
  else if (event.code === "KeyC") $("computer").hidden ? openComputer() : closeAll();
  else if (event.code === "KeyE" && near && $("talk").hidden && $("computer").hidden && $("test").hidden) near.computer ? openComputer() : talkTo(near.person);
  else if ($("computer").hidden) {
    keys.add(event.code);
    if (event.code.startsWith("Arrow")) event.preventDefault();
  }
});
addEventListener("keyup", (event) => keys.delete(event.code));
addEventListener("blur", () => keys.clear());
addEventListener("resize", resize);
canvas.addEventListener("pointerdown", (event) => canvas.setPointerCapture(event.pointerId));
canvas.addEventListener("pointermove", (event) => {
  if (!event.buttons) return;
  view.turn -= event.movementX * 0.005;
  view.tilt = THREE.MathUtils.clamp(view.tilt + event.movementY * 0.004, 0.12, 1.3);
});
canvas.addEventListener("wheel", (event) => { view.distance = THREE.MathUtils.clamp(view.distance + event.deltaY * 0.008, 3.5, 20); }, { passive: true });
$("open").onclick = openComputer;
$("shut").onclick = $("leave").onclick = closeAll;
$("hire").onclick = addAgent;

$("start").onclick = async () => {
  const model = $("model").value;
  closeAll();
  $("prompt").hidden = true;
  while (agents.length < DESKS.length) addAgent();
  $("test").hidden = false;
  await runSpeedTest({ model, drawing, setDetail, ask, worker: agents[0], size: () => `${canvas.width} x ${canvas.height}`, graphics: graphicsName() });
};

function graphicsName() {
  const gl = renderer.getContext(), info = gl.getExtension("WEBGL_debug_renderer_info");
  return gl.getParameter(info ? info.UNMASKED_RENDERER_WEBGL : gl.RENDERER);
}

for (let i = 0; i < 3; i++) addAgent();
setDetail(false);
requestAnimationFrame(frame);
window.office = { player, agents, staff, view, drawing, renderer, world, isBlocked };
