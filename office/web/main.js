// Input, the two camera views, conversations, and the office computer.
import * as T from 'three';
import { golden } from './golden.js';
import { clock, drawBuild, startFresh, words } from './build.js';
import { closeComputer, el, openComputer, refresh, selected, setLeave } from './computer.js';
import { AGENTS, PLANTS, SOLID, V, buildOffice } from './kit.js';
import { mirrorRoom, spreadLight, standAt } from './light.js';
import { loadSurfaces } from './materials.js';
import { outside } from './outside.js';
import { Post, film } from './post.js';
import { Quality, STEPS, tooSoon } from './quality.js';
import { ask, current, objective, reviewer, secretary, state } from './quest.js';
import { close, drawTeam, showRecord } from './record.js';
import { Shadows } from './shadows.js';
import { runSpeedTest } from './speedtest.js';
import { JOBS, STATES, agentSays, isBusy, managerSays, news as teamNews, now, reviewerSays, roadmap, send, status } from './team.js';

const $ = (id) => document.getElementById(id);
const canvas = $('view');
const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
// Things in the player's own office. The marker floats at height y.
const THINGS = {
  desk: { x: 7.6, z: -5.95, y: 1.75, use: 'Use your computer' },
  shelf: { x: 9.3, z: -5, y: 2.05, use: 'Look at your projects' },
};
const ALWAYS_HERE = 6;
const EYE = 1.6;
const { clamp } = T.MathUtils;

let renderer;
try {
  renderer = new T.WebGLRenderer({ canvas, antialias: false, powerPreference: 'high-performance' });
} catch (error) {
  $('load').textContent = 'This browser could not start 3D graphics. Try Chrome or Edge, and check that hardware acceleration is on.';
  throw error;
}
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = T.PCFSoftShadowMap;
renderer.shadowMap.autoUpdate = false;
renderer.autoClear = false;
renderer.setPixelRatio(1);

const post = new Post(renderer);
const scene = new T.Scene();
const cam = new T.PerspectiveCamera(golden.cam.fov, 1, 0.1, 1200);
const keys = new Set();
const pos = V(0, 0, 5.4);
const camPos = V(0, 0, 0);
const look = V(0, 0, 0);
const tmp = V(0, 0, 0);
const drawing = { paused: false, light: false, frames: 0 };
const graphics = { choice: 'auto', light: false, scale: 1 };

let kit;
let shadows;
let firstPerson = false;
let yaw = golden.cam.yaw;
let pitch = golden.cam.pitch;
let otherPitch = 0.04; // the up and down angle to restore when the view changes back
let zoom = 1;
let face = Math.PI;
let stride = 0;
let speed = 0;
let turn = 0; // how fast the arrow keys turn the view
let turned = false; // the view has turned, and the player still has to face that way
let looking = false; // the mouse was turning the view before a panel opened
let goal = null;
let near = null; // an agent's number, 'desk', 'shelf', or null
let talk = null;
let hired = ALWAYS_HERE;
let testing = false;
let noticed = ''; // the last thing the team needed that the player has seen on the Build screen
let news = null; // what the team needs that the player has not seen yet
let snap = true;
let time = 0;

/* ---------- panels ---------- */

const tags = AGENTS.map((agent, i) => {
  const tag = el('button', '', { className: 'tag', tabIndex: -1, onclick: () => open(i) });
  tag.append(el('span', agent.name), el('small', ''));
  $('tags').append(tag);
  return tag;
});
function showTeam() {
  drawTeam(AGENTS.slice(0, hired), current());
  const seats = AGENTS.length - ALWAYS_HERE + 3;
  $('hire').disabled = hired === AGENTS.length;
  $('hire').textContent = $('hire').disabled ? `All ${seats} desks are full` : `Add an agent (${hired - ALWAYS_HERE + 3} of ${seats} desks)`;
}

function setTeam(count) {
  hired = Math.min(count, AGENTS.length);
  kit.agents.forEach((agent, i) => (agent.g.visible = i < hired));
  showTeam();
}

function closeAll() {
  talk = null;
  $('say').hidden = true;
  if (!$('comp').hidden) {
    closeComputer();
    canvas.focus();
  }
}

/** Let the mouse turn the view without holding a button. */
function catchMouse() {
  looking = false;
  // The browser can refuse, for example right after Escape. Dragging still works then.
  Promise.resolve(canvas.requestPointerLock()).catch(() => {});
}
/** Give the mouse back, because there is something to click. */
function freeMouse() {
  looking ||= Boolean(document.pointerLockElement);
  document.exitPointerLock();
}
function goBack() {
  closeAll();
  if (looking) catchMouse();
}

/** Show what someone says and the replies to choose from. */
function converse({ say, choices }) {
  const speaker = talk;
  const pick = async (then) => {
    if (typeof then === 'string') return ($('line').textContent = then);
    const buttons = $('ask').querySelectorAll('button');
    buttons.forEach((button) => (button.disabled = true));
    try {
      const next = await then();
      if (next && talk === speaker) return converse(next);
    } catch (error) {
      if (talk === speaker) $('line').textContent = error.message;
    }
    buttons.forEach((button) => (button.disabled = false));
  };
  $('line').textContent = say;
  $('ask').replaceChildren(...choices.map(([label, then]) => el('button', label, { onclick: () => pick(then) })), el('button', 'Goodbye', { onclick: goBack }));
}

/** What someone says when the player walks up to them. */
function greet({ id, say }) {
  const quest = current(), team = state.team;
  if (id === 'secretary' && quest) {
    const { say, choices } = secretary(state.quests, state.xp, sitDown);
    return { say, choices: [...choices, ...(team ? [['What is the AI team doing?', teamNews(team)]] : [])] };
  }
  if (id === 'reviewer' && quest) {
    const own = reviewer(quest, sitDown), about = reviewerSays(team, sitDown);
    return about ? { ...about, choices: [...about.choices, ...(quest.started && !quest.finished ? [['Check my own work', () => own]] : [])] } : own;
  }
  if (id === 'manager' && team) return managerSays(team, sitDown);
  if (id in JOBS && team) return agentSays(id, team, sitDown);
  return { say: say ?? 'I can\'t reach your saved progress. Try again in a moment.', choices: [] };
}

function open(i) {
  if (testing) return;
  closeAll();
  freeMouse();
  keys.clear();
  talk = i;
  goal = null;
  $('say').hidden = false;
  $('who').textContent = AGENTS[i].name;
  converse(greet(AGENTS[i]));
}

/** Open the office computer. what is a team member to read about, or 'new' for a new project. */
async function sitDown(tab, what) {
  if (testing) return;
  closeAll();
  freeMouse();
  keys.clear();
  showTeam();
  close();
  if (tab === 'build' && what) startFresh();
  openComputer(tab);
  redraw();
  if (tab === 'team' && what) showRecord(what).catch(() => {});
  const menu = $('model');
  try {
    const { models } = await ask('/api/models');
    const chosen = menu.value || 'qwen3.5:4b';
    menu.replaceChildren(...models.map((name) => new Option(name, name, false, name === chosen)));
    if (!models.length) menu.add(new Option('No models downloaded', ''));
  } catch (error) {
    menu.replaceChildren(new Option(error.message, ''));
  }
  canTest();
}
const canTest = () => ($('start').disabled = !$('model').value || Boolean(state.team?.busy));

/** Draw everything in the room that depends on saved progress and on what the team is doing. */
function redraw() {
  const quest = current(), project = state.team?.open, going = now(state.team);
  if (!quest) return;
  showTeam();
  tags.forEach((tag, i) => {
    const { id } = AGENTS[i], word = status(id, quest, state.team);
    tag.querySelector('small').textContent = word;
    tag.classList.toggle('busy', isBusy(id));
    tag.classList.toggle('needs', word === STATES['needs you']);
  });
  const need = going?.needs ? JSON.stringify([project.name, going.text, project.history[0].id]) : '';
  if (!$('comp').hidden && selected() === 'build') noticed = need;
  news = need && need !== noticed ? going : null;
  showJob(project, going);
  document.title = `${going?.busy ? 'Working: ' : news ? 'Needs you: ' : ''}Homegrown`;
  $('next').firstChild.textContent = quest.started ? quest.title : 'New quest';
  $('next').lastChild.textContent = `${objective(quest).text}.`;
  drawWall(quest, project);
}

function showJob(project, going) {
  const panel = $('job'), [title, text, live] = panel.children, { busy } = state.team ?? {};
  panel.hidden = !going;
  if (!going) return;
  panel.classList.toggle('needs', Boolean(news));
  title.textContent = project.title;
  // Only changes are read aloud, so leave text alone if it is the same.
  if (text.textContent !== `${going.text}.`) text.textContent = `${going.text}.`;
  live.textContent = busy ? `${busy.text ? `${words(busy.text)} words` : 'Reading'}, ${clock(busy.seconds)}` : '';
}

/** The board shows the project the team is on, or else the quest. */
function drawWall(quest, project) {
  const plan = project && roadmap(project), title = plan ? project.title : quest.started ? quest.title : 'New quest', steps = plan ?? quest.steps;
  const wall = JSON.stringify([title, steps, state.xp]);
  if (kit.shown === wall) return;
  kit.shown = wall;
  kit.drawBoard(title, steps);
  for (const { id, finished } of state.quests) kit.trophies[id].visible = Boolean(finished);
}

state.changed = () => {
  refresh();
  redraw();
};

let poll;
let missed = 0;
/** While someone works, look again every second, and draw less so the AI gets the computer. */
state.teamChanged = () => {
  const started = state.team.busy?.seconds === 0; // show quickly who took the work
  missed = 0;
  drawBuild();
  redraw();
  canTest();
  if (!testing) drawing.light = Boolean(state.team.busy);
  clearTimeout(poll);
  if (state.team.busy) poll = setTimeout(follow, started ? 300 : 1000);
};

async function follow() {
  try {
    await send('look');
  } catch (error) {
    if (++missed < 3) return (poll = setTimeout(follow, 1000));
    // The office was closed, so nobody is working any more.
    state.team = null;
    drawing.light = false;
    drawBuild(error.message);
    redraw();
    showJob({ title: 'The office is closed' }, { text: 'Nobody is working. Start it again from the terminal' });
  }
}

const toggleComputer = () => ($('comp').hidden ? sitDown() : goBack());
const project = () => (current()?.started ? 'project' : 'quests');
const use = () => {
  if (near === 'desk') sitDown(news ? 'build' : project());
  else if (near === 'shelf') sitDown('portfolio');
  else if (near !== null) open(near);
};

function setView(first) {
  if (first === firstPerson) return;
  firstPerson = first;
  [pitch, otherPitch] = [otherPitch, pitch];
  if (first) yaw = face + Math.PI;
  snap = true;
  $('b-view').lastChild.textContent = first ? 'Third person' : 'First person';
}

/* ---------- graphics quality ---------- */

let quality;
function setQuality(choice) {
  const { light, scale } = choice === 'auto' ? STEPS[quality.step] : { light: choice === 'light', scale: choice === 'light' ? 0.85 : 1 };
  Object.assign(graphics, { choice, light, scale });
  $('quality').value = choice;
  localStorage.setItem('quality', choice);
}

function adjust(seconds) {
  if (graphics.choice !== 'auto' || testing || drawing.light || last - opened < 1500 || !quality.frame(seconds)) return;
  setQuality('auto');
  localStorage.setItem('step', quality.step);
}

/** The seconds between two pictures of this screen. */
const screenTick = () => new Promise((done) => {
  const times = [], count = (now) => {
    if (times.push(now) < 14) return requestAnimationFrame(count);
    done(times.slice(1).map((time, i) => (time - times[i]) / 1000).sort((a, b) => a - b)[6]);
  };
  requestAnimationFrame(count);
});

let W = 1, H = 1;
function resize() {
  const ratio = Math.min(devicePixelRatio || 1, 2) * (drawing.light ? Math.min(graphics.scale, 0.75) : graphics.scale);
  W = Math.max(2, Math.round(canvas.clientWidth * ratio));
  H = Math.max(2, Math.round(canvas.clientHeight * ratio));
  if (canvas.width === W && canvas.height === H) return;
  renderer.setSize(W, H, false);
  post.size = { width: W, height: H };
}

/* ---------- input ---------- */

addEventListener('keydown', (event) => {
  if (event.metaKey || event.ctrlKey || event.altKey || event.target.closest('select, input, textarea')) return;
  const { code } = event;
  const away = !$('comp').hidden;
  if (!away && /^Arrow/.test(code)) event.preventDefault();
  if (!away) keys.add(code);
  if (event.repeat || (away && code !== 'KeyC' && code !== 'Escape')) return;
  if (code === 'KeyE') talk !== null ? goBack() : use();
  else if (code === 'KeyC') toggleComputer();
  else if (code === 'KeyV') setView(!firstPerson);
  else if (code === 'Escape') goBack();
});
addEventListener('keyup', (event) => keys.delete(event.code));
addEventListener('blur', () => keys.clear());

const tried = new Set();
/** The hint stays until the player has walked and looked around. */
function tries(control) {
  if (tried.add(control).size === 2) $('hint').hidden = true;
}

let drag = null;
function turnView(dx, dy, rate) {
  yaw -= dx * rate;
  pitch = firstPerson ? clamp(pitch + dy * rate, -1.2, 1.2) : clamp(pitch + dy * rate * 0.75, -0.12, 0.75);
  turned = true;
  tries('look');
}
canvas.onpointerdown = (event) => {
  if (document.pointerLockElement) return;
  drag = { x: event.clientX, y: event.clientY, moved: 0 };
  canvas.setPointerCapture(event.pointerId);
  canvas.focus();
};
canvas.onpointermove = (event) => {
  if (document.pointerLockElement) return turnView(event.movementX, event.movementY, 0.0024);
  if (!drag) return;
  const dx = event.clientX - drag.x, dy = event.clientY - drag.y;
  Object.assign(drag, { x: event.clientX, y: event.clientY, moved: drag.moved + Math.abs(dx) + Math.abs(dy) });
  if (drag.moved >= 6) turnView(dx, dy, 0.0055);
};
canvas.onpointerup = (event) => {
  if (document.pointerLockElement) return use();
  const click = drag && drag.moved < 6;
  drag = null;
  if (!click) return;
  if (event.pointerType === 'mouse') {
    closeAll();
    return catchMouse();
  }
  const box = canvas.getBoundingClientRect(), ray = new T.Raycaster();
  ray.setFromCamera(new T.Vector2(((event.clientX - box.left) / box.width) * 2 - 1, 1 - ((event.clientY - box.top) / box.height) * 2), cam);
  const spot = ray.ray.intersectPlane(new T.Plane(V(0, 1, 0), 0), V(0, 0, 0));
  if (!spot || Math.abs(spot.x) > 10 || spot.z < -8 || spot.z > golden.front) return;
  closeAll();
  goal = { x: spot.x, z: spot.z, stuck: 0 };
};
canvas.onpointercancel = () => (drag = null);
canvas.oncontextmenu = (event) => event.preventDefault();
canvas.addEventListener('wheel', (event) => {
  event.preventDefault();
  if (!firstPerson) zoom = clamp(zoom * Math.exp(event.deltaY * 0.001), 0.45, 1.5);
}, { passive: false });

$('b-view').onclick = () => setView(!firstPerson);
$('b-comp').onclick = toggleComputer;
$('shut').onclick = goBack;
setLeave(goBack);
$('prompt').onclick = use;
$('hire').onclick = () => setTeam(hired + 1);
$('quality').onchange = () => setQuality($('quality').value);

$('start').onclick = async () => {
  const model = $('model').value;
  closeAll();
  setTeam(AGENTS.length);
  testing = true;
  $('test').hidden = false;
  await runSpeedTest({
    model, drawing, ask,
    setDetail: (light) => (drawing.light = light),
    setWorking: (on) => (tags[0].querySelector('small').textContent = on ? 'Working' : 'Idle'),
    size: () => `${canvas.width} x ${canvas.height}, ${graphics.light ? 'light' : 'full'} effects, ${firstPerson ? 'first' : 'third'} person`,
    graphics: graphicsName(),
  });
  testing = false;
};

function graphicsName() {
  const gl = renderer.getContext(), info = gl.getExtension('WEBGL_debug_renderer_info');
  return gl.getParameter(info ? info.UNMASKED_RENDERER_WEBGL : gl.RENDERER);
}

/* ---------- movement ---------- */

function isBlocked(x, z, r = 0.3) {
  if (Math.abs(x) > 9.55 || z < -7.5 || z > golden.front - 0.6) return true;
  return SOLID.some(([cx, cz, w, d]) => Math.hypot(Math.max(Math.abs(x - cx) - w, 0), Math.max(Math.abs(z - cz) - d, 0)) < r);
}
const ease = (from, to, amount) => from + Math.atan2(Math.sin(to - from), Math.cos(to - from)) * amount;

function walk(dt) {
  const down = (...codes) => codes.some((code) => keys.has(code));
  const ahead = down('KeyW', 'ArrowUp') - down('KeyS', 'ArrowDown');
  const side = down('KeyD') - down('KeyA');
  const turning = talk === null ? down('ArrowRight') - down('ArrowLeft') : 0;
  const running = down('ShiftLeft', 'ShiftRight');
  let dx = 0, dz = 0;
  turn += (turning * 2.2 - turn) * Math.min(1, dt * 12);
  if (turning) turnView(turn * dt, 0, 1);
  if (ahead || side) {
    if (talk !== null) goBack();
    goal = null;
    tries('walk');
    const length = Math.hypot(ahead, side);
    dx = (-Math.sin(yaw) * ahead + Math.cos(yaw) * side) / length;
    dz = (-Math.cos(yaw) * ahead - Math.sin(yaw) * side) / length;
  } else if (goal) {
    const length = Math.hypot(goal.x - pos.x, goal.z - pos.z);
    if (length < 0.12) goal = null;
    else [dx, dz] = [(goal.x - pos.x) / length, (goal.z - pos.z) / length];
  }
  const target = dx || dz ? (running ? 5.4 : 2.9) : 0;
  speed += (target - speed) * Math.min(1, dt * 12);
  if (target) {
    turned = false;
    face = ease(face, Math.atan2(dx, dz), Math.min(1, dt * 11));
    const x = pos.x + dx * target * dt, z = pos.z + dz * target * dt;
    let moved = 0;
    if (!isBlocked(x, pos.z)) { pos.x = x; moved += Math.abs(dx); }
    if (!isBlocked(pos.x, z)) { pos.z = z; moved += Math.abs(dz); }
    if (goal && moved < 0.4 && ++goal.stuck > 25) goal = null;
    stride += dt * (running ? 12 : 8.4);
  } else if (turned) {
    face = ease(face, yaw + Math.PI, Math.min(1, dt * 11));
    turned = Math.abs(Math.sin((yaw + Math.PI - face) / 2)) > 0.005;
  }
  if (firstPerson) face = yaw + Math.PI;
  return running;
}

function animate(dt, running) {
  const quiet = calm || drawing.light, now = quiet ? 0 : time;
  const player = kit.player, amount = Math.min(1, speed / 2.9), swing = Math.sin(stride) * amount;
  player.g.position.copy(pos);
  player.g.rotation.y = face;
  player.center.set(pos.x, 0.9, pos.z);
  player.legs[0].rotation.x = swing * 0.62;
  player.legs[1].rotation.x = -swing * 0.62;
  player.arms[0].rotation.x = -swing * 0.7;
  player.arms[1].rotation.x = swing * 0.7;
  player.knees[0].rotation.x = Math.max(0, Math.cos(stride)) * amount * 0.95;
  player.knees[1].rotation.x = Math.max(0, -Math.cos(stride)) * amount * 0.95;
  player.body.rotation.x = amount * 0.05 * (running ? 2.4 : 1);
  player.body.position.y = Math.abs(Math.cos(stride)) * amount * 0.03 + Math.sin(now * 1.8) * 0.004;
  kit.agents.slice(0, hired).forEach((person, i) => {
    const agent = AGENTS[i], talking = talk === i, close = talking || Math.hypot(pos.x - agent.x, pos.z - agent.z) < 3;
    const want = close ? Math.atan2(pos.x - agent.x, pos.z - agent.z) - agent.rot : Math.sin(now * 0.4 + i * 2) * 0.18;
    person.head.rotation.y += (clamp(Math.atan2(Math.sin(want), Math.cos(want)), -1.05, 1.05) - person.head.rotation.y) * Math.min(1, dt * 5);
    person.head.rotation.x = talking ? Math.sin(now * 5) * 0.06 : close ? -0.03 : 0.14 + Math.sin(now * 0.7 + i) * 0.03;
    // Hands only type while that person is really working, so this one keeps moving in the light office too.
    const typing = isBusy(agent.id) && !calm ? Math.sin(time * 0.8) > -0.6 ? 0.07 : 0 : 0;
    person.arms.forEach((arm, n) => {
      const move = talking && !quiet ? Math.sin(now * 2.2 + n * 2) * 0.22 - 0.15 : Math.sin(time * 15 + n * 2.6) * typing;
      arm.rotation.x = person.rest.arm + move;
    });
  });
  if (!quiet) kit.ticks.forEach((tick) => tick(now));
}

function findNear() {
  const spots = AGENTS.slice(0, hired).map(({ x, z }, i) => ({ id: i, x, z }));
  for (const id in THINGS) spots.push({ id, ...THINGS[id] });
  near = null;
  let best = 2.7;
  for (const { id, x, z } of spots) {
    const dx = x - pos.x, dz = z - pos.z, gap = Math.hypot(dx, dz);
    // In first person, only what you are facing counts.
    if (gap >= best || (firstPerson && (-Math.sin(yaw) * dx - Math.cos(yaw) * dz) / gap < 0.5)) continue;
    best = gap;
    near = id;
  }
}

/* ---------- cameras ---------- */

function aimFirst(dt) {
  if (talk !== null) {
    const { x, z } = AGENTS[talk], k = snap ? 1 : 1 - Math.exp(-dt * 7);
    const dx = x - pos.x, dz = z - pos.z;
    yaw = ease(yaw, Math.atan2(-dx, -dz), k);
    pitch += (Math.atan2(EYE - 0.8, Math.hypot(dx, dz)) - pitch) * k;
  }
  cam.position.set(pos.x, EYE, pos.z);
  look.set(pos.x - Math.sin(yaw) * Math.cos(pitch), EYE - Math.sin(pitch), pos.z - Math.cos(yaw) * Math.cos(pitch));
}

function aimThird(dt) {
  const { dist, h } = golden.cam, narrow = W / H < 0.8;
  if (talk !== null) {
    const agent = AGENTS[talk], k = snap ? 1 : (1 - Math.exp(-dt * 7)) * 0.7;
    const angle = agent.rot + (agent.id === 'secretary' ? -0.5 : 0.55), gap = narrow ? 2.9 : 2.3;
    camPos.lerp(tmp.set(agent.x + Math.sin(angle) * gap, 1.7, agent.z + Math.cos(angle) * gap), k);
    look.lerp(tmp.set(agent.x, narrow ? 0.8 : 0.88, agent.z), k);
  } else {
    const k = snap ? 1 : 1 - Math.exp(-dt * 14), shoulder = canvas.clientWidth > 620 ? 0.5 : 0;
    const x = pos.x + Math.cos(yaw) * shoulder, z = pos.z - Math.sin(yaw) * shoulder;
    const dx = Math.sin(yaw) * Math.cos(pitch), dz = Math.cos(yaw) * Math.cos(pitch);
    let gap = dist * zoom * (narrow ? 1.12 : 1);
    for (let n = 0; n < 24 && (Math.abs(x + dx * gap) > 9.6 || z + dz * gap > golden.front - 0.4 || z + dz * gap < -7.6); n++) gap *= 0.93;
    camPos.lerp(tmp.set(x + dx * gap, clamp(h + Math.sin(pitch) * gap, 0.35, 3.3), z + dz * gap), k);
    look.lerp(tmp.set(x, h - 0.1, z), k);
  }
  cam.position.copy(camPos);
}

function aim(dt) {
  if (firstPerson) aimFirst(dt);
  else aimThird(dt);
  cam.lookAt(look);
  cam.fov = firstPerson ? 62 : golden.cam.fov;
  cam.aspect = W / H;
  cam.updateProjectionMatrix();
  cam.updateMatrixWorld();
  snap = false;
  kit.player.g.visible = !firstPerson && talk === null && camPos.distanceTo(tmp.set(pos.x, 1.4, pos.z)) > 0.9;
  // Hide a plant that stands between the camera and the player.
  const ax = cam.position.x, az = cam.position.z, bx = look.x - ax, bz = look.z - az, length = bx * bx + bz * bz || 1;
  for (const mesh of kit.plants) {
    const [x, z] = PLANTS[mesh.userData.pid], u = clamp(((x - ax) * bx + (z - az) * bz) / length, 0, 0.9);
    mesh.visible = firstPerson || Math.hypot(ax + bx * u - x, az + bz * u - z) >= 0.95;
  }
}

function overlay() {
  const w = canvas.clientWidth, h = canvas.clientHeight, free = talk === null && $('comp').hidden;
  tags.forEach((tag, i) => {
    const { x, z } = AGENTS[i], gap = cam.position.distanceTo(tmp.set(x, 1.62, z));
    tmp.project(cam);
    // Whoever is at work or needs the player can be seen from anywhere.
    const far = tag.matches('.busy, .needs') ? 30 : 12;
    const show = free && i < hired && gap < far && tmp.z < 1 && Math.abs(tmp.x) < 1.05 && tmp.y < 0.93 && tmp.y > -0.8;
    tag.style.visibility = show ? 'visible' : 'hidden';
    if (!show) return;
    const px = (((tmp.x + 1) / 2) * w).toFixed(1), py = (((1 - tmp.y) / 2) * h).toFixed(1);
    tag.style.transform = `translate(${px}px,${py}px) translate(-50%,-100%) scale(${clamp(8 / gap, 0.66, 1.05).toFixed(2)})`;
    tag.style.zIndex = 1000 - Math.round(gap);
    tag.classList.toggle('near', near === i);
  });
  placeMarker(w, h, free);
  const prompt = $('prompt');
  prompt.hidden = near === null || !free || testing;
  if (prompt.hidden) return;
  const text = THINGS[near] ? THINGS[near].use : `Talk to ${near < ALWAYS_HERE ? 'the ' : ''}${AGENTS[near].name}`;
  if (prompt.lastChild.textContent !== text) prompt.lastChild.textContent = text;
}

/** Point at the next step. When it is off screen, the marker waits at the edge on that side. */
function placeMarker(w, h, free) {
  const marker = $('marker'), at = news?.who ?? (current() && objective(current()).at), person = AGENTS.find((agent) => agent.id === at);
  marker.hidden = !at || !free || testing;
  if (marker.hidden) return;
  const { x, y, z } = person ? { ...person, y: 2.15 } : THINGS[at];
  tmp.set(x, y, z).applyMatrix4(cam.matrixWorldInverse);
  const behind = tmp.z > -0.1, side = Math.sign(tmp.x) || 1;
  tmp.applyMatrix4(cam.projectionMatrix);
  const px = behind ? (side > 0 ? w : 0) : ((tmp.x + 1) / 2) * w, py = behind ? h / 2 : ((1 - tmp.y) / 2) * h;
  marker.style.transform = `translate(${clamp(px, 34, w - 34) - 11}px,${clamp(py, 150, h - 120) - 11}px)`;
}

/* ---------- loop ---------- */

let last = 0, opened = 0; // the first frames after opening are always slow
function frame(now) {
  requestAnimationFrame(frame);
  const gap = (now - last) / 1000;
  if (drawing.paused || !$('comp').hidden) { last = now; return; }
  if (drawing.light ? gap < 0.048 : tooSoon(gap)) return;
  last = now;
  adjust(gap);
  draw(Math.min(0.05, gap));
}

function draw(dt) {
  time += dt;
  resize();
  animate(dt, walk(dt));
  aim(dt);
  findNear();
  standAt(pos);
  post.time = time;
  scene.updateMatrixWorld(true);
  shadows.draw(scene, cam);
  film({ post, scene, cam, kit, W, H, light: graphics.light || drawing.light }, golden.post);
  overlay();
  drawing.frames++;
}

let counted = 0;
setInterval(() => {
  if (!$('comp').hidden) return (counted = drawing.frames);
  $('fps').textContent = `${drawing.frames - counted} frames per second in the office, ${graphics.light ? 'light' : 'full'} effects, ${Math.round(graphics.scale * 100)}% sharp`;
  counted = drawing.frames;
}, 1000);

const loading = outside(calm);
await document.fonts.load('700 40px Jost');
scene.background = new T.Color(golden.bg);
kit = buildOffice(golden, renderer, scene);
const [view] = await Promise.all([loading, loadSurfaces(renderer), spreadLight(kit).catch((error) => console.warn(error.message))]);
kit.root.add(view);
kit.norefl.push(...view.children.filter((mesh) => mesh.userData.norefl));
scene.add(kit.root);
shadows = new Shadows(renderer, kit);
setTeam(ALWAYS_HERE);
quality = new Quality(Number(localStorage.getItem('step')), await screenTick());
setQuality(localStorage.getItem('quality') ?? 'auto');
Object.values(kit.trophies).forEach((trophy) => (trophy.visible = false));
scene.updateMatrixWorld(true);
await mirrorRoom(renderer, scene, V(1.5, 1.8, 1.5), () => shadows.draw(scene, cam));
await ask('/api/progress').catch((error) => ($('next').lastChild.textContent = error.message));
await send('look').catch(() => {});
draw(0);
$('load').remove();
requestAnimationFrame((now) => { last = opened = now; frame(now); });

window.office = {
  pos, cam, isBlocked, setView, setTeam, setQuality, renderer, scene, drawing, graphics, kit, draw,
  aim: (to) => { if ('yaw' in to) yaw = to.yaw; if ('pitch' in to) pitch = to.pitch; if ('face' in to) face = to.face; snap = true; },
};
