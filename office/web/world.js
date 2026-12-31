import * as THREE from "three";
import { mergeGeometries } from "./vendor/BufferGeometryUtils.js";
import { RoundedBoxGeometry } from "./vendor/RoundedBoxGeometry.js";

export const SIZE = { x: 14, z: 9, wall: 4 };
export const AGENT_COLORS = ["#ff6b4a", "#12b8a6", "#ffb800", "#e8459b", "#3b82f6", "#7ac943", "#9b5de5"];
export const DESKS = [[-11.4, -5.6], [-7.9, -5.6], [-4.4, -5.6], [-11.4, -1.4], [-7.9, -1.4], [-11.4, 2.8], [-7.9, 2.8]];

const WHITE = "#ffffff", PURPLE = "#5b3df5", DARK = "#2a2160", WOOD = "#f2b880", GLASS = "#8fe3ff", LEAF = "#1fa866";

/** Collects simple shapes and merges them, so the whole room draws in a few calls. */
export class Batch {
  constructor() { this.parts = []; }

  add(geometry, color, x, y, z, turn = 0, tilt = 0) {
    const part = geometry.index ? geometry.toNonIndexed() : geometry;
    part.deleteAttribute("uv");
    part.rotateX(tilt).rotateY(turn).translate(x, y, z);
    const { r, g, b } = new THREE.Color(color);
    const colors = new Float32Array(part.attributes.position.count * 3);
    for (let i = 0; i < colors.length; i += 3) colors.set([r, g, b], i);
    part.setAttribute("color", new THREE.BufferAttribute(colors, 3));
    this.parts.push(part);
    return this;
  }

  box(color, w, h, d, x, y, z, turn, round = 0.04) {
    const shape = round ? new RoundedBoxGeometry(w, h, d, 2, Math.min(round, w / 2, h / 2, d / 2)) : new THREE.BoxGeometry(w, h, d);
    return this.add(shape, color, x, y, z, turn);
  }

  tube(color, top, bottom, h, x, y, z, sides = 20) { return this.add(new THREE.CylinderGeometry(top, bottom, h, sides), color, x, y, z); }
  ball(color, r, x, y, z) { return this.add(new THREE.SphereGeometry(r, 16, 12), color, x, y, z); }
  mesh(material) { return new THREE.Mesh(mergeGeometries(this.parts), material); }
}

function picture(width, height, draw) {
  const canvas = Object.assign(document.createElement("canvas"), { width, height });
  draw(canvas.getContext("2d"), width, height);
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.anisotropy = 4;
  return texture;
}

function skyline(c, w, h) {
  const sky = c.createLinearGradient(0, 0, 0, h);
  sky.addColorStop(0, "#4cc3ff"); sky.addColorStop(0.65, "#c8f1ff"); sky.addColorStop(1, "#ffe6b8");
  c.fillStyle = sky; c.fillRect(0, 0, w, h);
  c.fillStyle = "#fff6cf"; c.beginPath(); c.arc(w * 0.17, h * 0.27, h * 0.09, 0, 7); c.fill();
  [["#a9b8ff", 0.42, 58], ["#7f86f2", 0.28, 74]].forEach(([color, tall, step], layer) => {
    c.fillStyle = color;
    for (let x = -10, i = 0; x < w; x += step, i++) {
      const height = h * (tall + 0.2 * Math.abs(Math.sin(i * 2.3 + layer * 4)));
      c.fillRect(x, h - height, step - 8, height);
    }
  });
}

function roadmap(c, w, h) {
  c.fillStyle = DARK; c.fillRect(0, 0, w, h);
  c.fillStyle = WHITE; c.font = "700 58px system-ui, sans-serif"; c.fillText("Roadmap", 50, 88);
  const steps = [["Benchmark", "In progress", "#ffc93c"], ["Engine", "Next", "#7f7ab8"], ["Office computer", "Later", "#7f7ab8"], ["3D office", "Early preview", "#4be3c4"]];
  steps.forEach(([name, state, color], i) => {
    const x = 50 + i * ((w - 100) / 4);
    c.fillStyle = color; c.beginPath(); c.roundRect(x, 150, (w - 100) / 4 - 24, 22, 11); c.fill();
    c.fillStyle = WHITE; c.font = "600 34px system-ui, sans-serif"; c.fillText(name, x, 230);
    c.fillStyle = color; c.font = "28px system-ui, sans-serif"; c.fillText(state, x, 274);
  });
}

function sign(text, ground, ink = WHITE) {
  return (c, w, h) => {
    c.fillStyle = ground; c.fillRect(0, 0, w, h);
    c.fillStyle = ink; c.textAlign = "center"; c.textBaseline = "middle";
    const lines = text.split("\n");
    c.font = `700 ${h / (lines.length * 1.9)}px system-ui, sans-serif`;
    lines.forEach((line, i) => c.fillText(line, w / 2, h * (i + 0.5 + (0.5 - (i + 0.5) / lines.length) * 0.5) / lines.length));
  };
}

export function buildWorld(scene) {
  const solid = new Batch(), walls = new Batch(), glow = new Batch();
  const blocks = [];
  const block = (x, z, w, d) => blocks.push({ x0: x - w / 2, x1: x + w / 2, z0: z - d / 2, z1: z + d / 2 });
  const { x: X, z: Z, wall: H } = SIZE;

  // Floor, rugs, and wall base
  solid.box("#efe8ff", X * 2, 0.3, Z * 2, 0, -0.15, 0, 0, 0);
  for (let i = 0; i < 14; i++) solid.box(i % 2 ? "#e4daff" : "#ebe2ff", 2, 0.012, Z * 2, -13 + i * 2, 0.005, 0, 0, 0);
  solid.box("#b9f3e6", 11.6, 0.03, 13.4, -8, 0.02, -1.2, 0, 0);
  solid.box("#ffd9c9", 7.1, 0.03, 8.6, 10.3, 0.02, -4.6, 0, 0);
  solid.box("#ffe9a8", 6.6, 0.03, 5.4, 10, 0.02, 4.9, 0, 0);
  solid.tube("#d3c4ff", 3.1, 3.1, 0.04, 0.6, 0.03, -1.2, 48).tube("#bba6ff", 2.5, 2.5, 0.05, 0.6, 0.035, -1.2, 48);

  // Walls only face inward, so the camera can look in from outside.
  const wall = (color, w, x, z, turn) => walls.add(new THREE.PlaneGeometry(w, H), color, x, H / 2, z, turn);
  wall("#7c5cff", X * 2, 0, -Z, 0);
  wall("#ff8a5c", Z * 2, -X, 0, Math.PI / 2);
  wall("#18c5b0", Z * 2, X, 0, -Math.PI / 2);
  wall("#7c5cff", X * 2, 0, Z, Math.PI);

  const hang = (texture, w, h, x, y, z, turn = 0) => {
    const mesh = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ map: texture }));
    mesh.position.set(x, y, z);
    mesh.rotation.y = turn;
    scene.add(mesh);
  };
  const view = picture(3200, 512, skyline);
  for (const x of [-11.4, -7.9, -4.4, 8.6, 12]) {
    walls.add(new THREE.PlaneGeometry(3.06, 2.46), WHITE, x, 2.35, -Z + 0.01);
    // Each window shows its own slice of one long skyline.
    const slice = view.clone();
    slice.repeat.x = 0.2;
    slice.offset.x = (x + X) / (X * 2) * 0.8;
    hang(slice, 2.85, 2.25, x, 2.35, -Z + 0.02);
  }
  walls.add(new THREE.PlaneGeometry(7, 2.7), WHITE, 1.5, 2.45, -Z + 0.01);
  hang(picture(1400, 520, roadmap), 6.8, 2.5, 1.5, 2.45, -Z + 0.02);
  hang(picture(1024, 384, sign("Real work.\nReal tests.", "#ff5c7a")), 5, 1.9, -X + 0.02, 2.4, 1.5, Math.PI / 2);
  hang(picture(1024, 384, sign("Review", "#0d7f74")), 3.6, 1.35, X - 0.02, 2.5, 5, -Math.PI / 2);

  // Agent desks. The chair is behind the desk, so agents face the room.
  DESKS.forEach(([x, z], i) => {
    const color = AGENT_COLORS[i];
    solid.box(WHITE, 2.1, 0.09, 0.95, x, 0.78, z + 0.55);
    solid.box(color, 2.1, 0.5, 0.06, x, 0.5, z + 0.99);
    solid.box(WHITE, 0.08, 0.74, 0.8, x - 0.96, 0.38, z + 0.55).box(WHITE, 0.08, 0.74, 0.8, x + 0.96, 0.38, z + 0.55);
    solid.box(DARK, 0.86, 0.54, 0.05, x - 0.5, 1.2, z + 0.6).tube(DARK, 0.03, 0.12, 0.14, x - 0.5, 0.89, z + 0.6);
    glow.add(new THREE.PlaneGeometry(0.78, 0.46), GLASS, x - 0.5, 1.2, z + 0.57, Math.PI);
    glow.tube(color, 0.07, 0.07, 0.01, 0, 0, 0).parts.at(-1).rotateX(Math.PI / 2).translate(x - 0.5, 1.2, z + 0.63);
    solid.box("#cfc6ff", 0.55, 0.03, 0.2, x + 0.25, 0.84, z + 0.42).tube("#ffc93c", 0.06, 0.05, 0.12, x + 0.8, 0.88, z + 0.6);
    solid.box(color, 0.56, 0.1, 0.52, x, 0.5, z - 0.3).box(color, 0.56, 0.62, 0.1, x, 0.86, z - 0.6).tube(DARK, 0.05, 0.28, 0.44, x, 0.22, z - 0.3);
    block(x, z + 0.55, 2.1, 0.95);
    block(x, z - 0.3, 0.6, 0.7);
  });

  // Manager
  solid.box(PURPLE, 3, 0.95, 0.9, 1.5, 0.5, -5.6, 0, 0.12).box(WHITE, 3.2, 0.08, 1.05, 1.5, 1, -5.6);
  solid.box("#ffc93c", 0.5, 0.04, 0.36, 0.7, 1.06, -5.6, 0.2).box(WHITE, 0.4, 0.03, 0.3, 2.2, 1.06, -5.5, -0.2);
  block(1.5, -5.6, 3.2, 1.05);

  // Secretary
  solid.box("#ff5c7a", 3.4, 1, 0.8, -1.9, 0.52, 5.1, 0, 0.2).box(WHITE, 3.6, 0.08, 0.95, -1.9, 1.06, 5.1);
  solid.box(DARK, 0.8, 0.5, 0.05, -1.1, 1.42, 5).tube(DARK, 0.03, 0.12, 0.12, -1.1, 1.14, 5).tube(WHITE, 0.09, 0.07, 0.22, -3.1, 1.2, 5.1).ball("#ffc93c", 0.17, -3.1, 1.42, 5.1);
  block(-1.9, 5.1, 3.6, 0.95);

  // Reviewer: work goes in one side and comes out approved or sent back
  solid.box("#0fae9c", 3.4, 0.86, 1.1, 10, 0.45, 5.2, 0, 0.12).box(WHITE, 3.6, 0.08, 1.2, 10, 0.92, 5.2);
  solid.box("#ff6b4a", 0.8, 0.14, 0.7, 8.9, 1.02, 5.2).box("#7ac943", 0.8, 0.14, 0.7, 11.1, 1.02, 5.2);
  solid.box(DARK, 0.12, 1.2, 0.12, 9.5, 1.5, 5.2).box(DARK, 0.12, 1.2, 0.12, 10.5, 1.5, 5.2).box(DARK, 1.12, 0.14, 0.3, 10, 2.12, 5.2);
  glow.box("#fff3b8", 0.8, 0.05, 0.2, 10, 2.03, 5.2);
  block(10, 5.2, 3.6, 1.2);

  // Player's office
  const side = { frame: new Batch(), glass: new Batch() }, front = { frame: new Batch(), glass: new Batch() };
  const pane = (part, w, d, x, z) => {
    part.glass.box("#a8ecff", w, 2.7, d, x, 1.4, z, 0, 0);
    part.frame.box(PURPLE, w + 0.08, 0.1, d + 0.08, x, 2.78, z).box(PURPLE, w + 0.08, 0.1, d + 0.08, x, 0.06, z);
    block(x, z, w + 0.05, d + 0.05);
  };
  pane(side, 0.06, 5.2, 6.6, -6.4);
  pane(side, 0.06, 1.7, 6.6, -1.1);
  pane(front, 7.4, 0.06, 10.3, -0.25);
  side.frame.box(PURPLE, 0.12, 2.8, 0.12, 6.6, 1.4, -3.8).box(PURPLE, 0.12, 2.8, 0.12, 6.6, 1.4, -1.95).box("#ffc93c", 0.16, 0.34, 1.97, 6.6, 2.72, -2.87);
  solid.box(WOOD, 3, 0.1, 1.2, 10.3, 0.8, -6.4).box(WHITE, 0.5, 0.74, 1, 9.1, 0.38, -6.4).box(WHITE, 0.5, 0.74, 1, 11.5, 0.38, -6.4);
  solid.box(DARK, 1.7, 0.86, 0.06, 10.3, 1.42, -6.7).tube(DARK, 0.05, 0.22, 0.2, 10.3, 0.93, -6.7).box("#cfc6ff", 0.8, 0.03, 0.26, 10.3, 0.87, -6.1);
  glow.add(new THREE.PlaneGeometry(1.6, 0.76), "#5ff0d8", 10.3, 1.42, -6.66);
  solid.box("#ff5c7a", 0.6, 0.1, 0.58, 10.3, 0.5, -5.1).box("#ff5c7a", 0.6, 0.7, 0.1, 10.3, 0.9, -4.8).tube(DARK, 0.05, 0.3, 0.44, 10.3, 0.22, -5.1);
  block(10.3, -6.4, 3, 1.2); block(10.3, -5, 0.6, 0.7);
  for (const y of [0.5, 1.15, 1.8]) solid.box(WOOD, 0.45, 0.07, 3, 13.6, y, -3.6);
  solid.box(WHITE, 0.45, 2, 0.08, 13.6, 1, -5.1).box(WHITE, 0.45, 2, 0.08, 13.6, 1, -2.1);
  block(13.6, -3.6, 0.6, 3.2);
  solid.box("#3b82f6", 2.4, 0.45, 0.95, 9, 0.35, -1.1, 0, 0.14).box("#3b82f6", 2.4, 0.6, 0.28, 9, 0.75, -0.7, 0, 0.12).box("#ffc93c", 0.5, 0.42, 0.16, 8.3, 0.75, -1, 0.2, 0.08);
  block(9, -1, 2.5, 1.1);

  // Plants and lounge
  for (const [x, z, s] of [[-13.1, 7.9, 1.3], [-5.4, 7.9, 1.1], [5.6, 8, 1.2], [13.2, 8, 1.3], [5.6, -8.1, 1.2], [-2.3, -8.1, 1.1], [13.1, -8.1, 1.1], [-5.3, 2.9, 1]]) {
    solid.tube("#ffc93c", 0.32 * s, 0.24 * s, 0.5 * s, x, 0.25 * s, z).ball(LEAF, 0.42 * s, x, 0.85 * s, z).ball("#2cc47c", 0.34 * s, x + 0.2 * s, 1.2 * s, z).ball("#17915a", 0.3 * s, x - 0.22 * s, 1.15 * s, z + 0.1);
    block(x, z, 0.7 * s, 0.7 * s);
  }
  solid.box("#ffb800", 2.8, 0.45, 1, -9.4, 0.35, 7.6, 0, 0.14).box("#ffb800", 2.8, 0.6, 0.28, -9.4, 0.75, 8.05, 0, 0.12).tube(WHITE, 0.6, 0.6, 0.07, -9.4, 0.45, 6.1).tube(DARK, 0.06, 0.3, 0.42, -9.4, 0.21, 6.1);
  block(-9.4, 7.7, 2.9, 1.2); block(-9.4, 6.1, 1.1, 1.1);

  // Centerpiece
  solid.tube(PURPLE, 0.95, 1.2, 0.5, 0.6, 0.27, -1.2, 32).tube(WHITE, 1, 1, 0.08, 0.6, 0.55, -1.2, 32);
  glow.tube("#5ff0d8", 0.8, 0.8, 0.02, 0.6, 0.6, -1.2, 32);
  block(0.6, -1.2, 2, 2);

  const paint = new THREE.MeshLambertMaterial({ vertexColors: true });
  const room = solid.mesh(paint), sides = walls.mesh(paint);
  room.castShadow = room.receiveShadow = true;
  const lights = glow.mesh(new THREE.MeshBasicMaterial({ vertexColors: true }));
  const clear = new THREE.MeshLambertMaterial({ vertexColors: true, transparent: true, opacity: 0.22, depthWrite: false });
  const [sideWall, frontWall] = [side, front].map(({ frame, glass }) => {
    const group = new THREE.Group(), edges = frame.mesh(paint);
    edges.castShadow = true;
    return group.add(edges, glass.mesh(clear));
  });
  sides.receiveShadow = true;
  scene.add(room, sides, lights, sideWall, frontWall);

  const core = new THREE.Group();
  core.position.set(0.6, 1.85, -1.2);
  const orb = new THREE.Mesh(new THREE.IcosahedronGeometry(0.62, 1), new THREE.MeshLambertMaterial({ color: "#5ff0d8", emissive: "#14b8a6", emissiveIntensity: 0.6, flatShading: true }));
  const rings = ["#ff5c7a", "#ffc93c", "#7c5cff"].map((color, i) => {
    const ring = new THREE.Mesh(new THREE.TorusGeometry(0.9 + i * 0.16, 0.035, 8, 48), new THREE.MeshBasicMaterial({ color }));
    ring.rotation.set(1.1 + i, i * 0.8, 0);
    return ring;
  });
  core.add(orb, ...rings);
  scene.add(core);

  scene.background = new THREE.Color("#bfe9ff");
  scene.add(new THREE.HemisphereLight("#ffffff", "#cdbcff", 2.1));
  const sun = new THREE.DirectionalLight("#fff1d6", 2);
  sun.position.set(9, 18, 11);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  Object.assign(sun.shadow.camera, { left: -18, right: 18, top: 16, bottom: -16, near: 1, far: 50 });
  sun.shadow.normalBias = 0.05;
  scene.add(sun);

  return {
    blocks, sideWall, frontWall,
    animate(time) {
      orb.rotation.y = time * 0.5;
      core.position.y = 1.85 + Math.sin(time * 1.4) * 0.06;
      rings.forEach((ring, i) => { ring.rotation.z = time * (0.5 + i * 0.2); ring.rotation.x = 1.1 + i + time * 0.25; });
    },
  };
}
