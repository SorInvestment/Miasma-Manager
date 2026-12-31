import * as THREE from "three";
import { AGENT_COLORS, Batch, DESKS } from "./world.js";

const body = new THREE.MeshLambertMaterial({ vertexColors: true });
const shadow = new THREE.MeshBasicMaterial({ color: "#2a2160", transparent: true, opacity: 0.18, depthWrite: false });
const SKIN = ["#f6c9a4", "#8d5a3b", "#d99b6c", "#fadcc0", "#6b4226", "#c98558"];
const HAIR = ["#2b1b17", "#7a3b1d", "#f0b429", "#1b1b3a", "#d9572b", "#4a2c6d"];

export const STAFF = [
  { name: "Manager", at: [1.5, -6.9], shirt: "#5b3df5", look: 0, job: "Turns your idea into a plan, then assigns the tasks.", says: "I'm not connected yet. Once the engine is built, tell me an idea and I'll bring you a plan to approve." },
  { name: "Secretary", at: [-1.9, 4.1], shirt: "#ff5c7a", look: 1, job: "Answers questions about each agent from saved records.", says: "I don't have any records yet. When the agents start working, I'll keep their history and test scores." },
  { name: "Reviewer", at: [10, 3.9], shirt: "#0fae9c", look: 2, job: "Tests finished work, then approves it or sends it back.", says: "Nothing to review yet. When work arrives, I'll run the tests and check what really changed." },
];

const AGENTS = [
  ["Builder", "Writes new functions and small scripts."],
  ["Fixer", "Finds and fixes bugs."],
  ["Upgrader", "Adds features to code that already works."],
];

export class Person {
  constructor({ name, at, shirt, look = 0, job = "", says = "", turn = 0, seated = false, state = "Not connected" }) {
    Object.assign(this, { name, shirt, job, says, seated, stride: 0, phase: look * 1.7 });
    const skin = SKIN[look % SKIN.length], hair = HAIR[look % HAIR.length], pants = "#2a2160";
    const torso = new Batch()
      .add(new THREE.CapsuleGeometry(0.25, 0.34, 4, 14), shirt, 0, 1, 0)
      .ball(skin, 0.27, 0, 1.6, 0)
      .add(new THREE.SphereGeometry(0.295, 16, 10, 0, Math.PI * 2, 0, Math.PI * 0.5), hair, 0, 1.64, -0.03, 0, -0.25)
      .ball("#1d1747", 0.034, -0.095, 1.6, 0.25).ball("#1d1747", 0.034, 0.095, 1.6, 0.25)
      .box("#ffffff", 0.12, 0.16, 0.02, 0.11, 1.12, 0.245);
    if (look % 2) torso.ball(hair, 0.13, 0, 1.72, -0.28);
    this.group = new THREE.Group();
    this.torso = torso.mesh(body);
    const limb = (color, end, w, length, x, y) => {
      const mesh = new Batch().add(new THREE.CapsuleGeometry(w, length, 3, 8), color, 0, -length / 2 - w * 0.3, 0).ball(end, w * 1.15, 0, -length - w * 0.4, w * 0.35).mesh(body);
      mesh.position.set(x, y, 0);
      return mesh;
    };
    this.legs = [-0.12, 0.12].map((x) => limb(pants, "#ffffff", 0.1, 0.46, x, 0.68));
    this.arms = [-0.31, 0.31].map((x) => limb(shirt, skin, 0.075, 0.36, x, 1.24));
    this.blob = new THREE.Mesh(new THREE.CircleGeometry(0.42, 20).rotateX(-Math.PI / 2), shadow);
    this.blob.position.y = 0.06;
    this.group.add(this.torso, ...this.legs, ...this.arms, this.blob);
    this.group.position.set(at[0], 0, at[1]);
    this.group.rotation.y = turn;
    if (name) this.makeLabel();
    this.setState(state);
  }

  makeLabel() {
    this.canvas = Object.assign(document.createElement("canvas"), { width: 384, height: 128 });
    this.texture = new THREE.CanvasTexture(this.canvas);
    this.texture.colorSpace = THREE.SRGBColorSpace;
    this.label = new THREE.Sprite(new THREE.SpriteMaterial({ map: this.texture, depthWrite: false }));
    this.label.scale.set(1.5, 0.5, 1);
    this.label.position.y = this.seated ? 2.12 : 2.35;
    this.group.add(this.label);
  }

  setState(state) {
    if (state === this.state) return;
    this.state = state;
    if (!this.label) return;
    const c = this.canvas.getContext("2d");
    c.clearRect(0, 0, 384, 128);
    c.fillStyle = "#1d1747"; c.beginPath(); c.roundRect(24, 6, 336, 112, 28); c.fill();
    c.textAlign = "center"; c.fillStyle = "#fff"; c.font = "700 44px system-ui, sans-serif"; c.fillText(this.name, 192, 56);
    c.fillStyle = state === "Working" ? "#ffc93c" : "#c9c0ff"; c.font = "600 30px system-ui, sans-serif"; c.fillText(state, 192, 98);
    this.texture.needsUpdate = true;
  }

  animate(time, speed = 0) {
    this.stride += speed * 0.075;
    const swing = Math.sin(this.stride) * Math.min(speed / 4, 1) * 0.75;
    const breathe = Math.sin(time * 1.8 + this.phase) * 0.012;
    if (this.seated) {
      this.torso.position.y = -0.14 + breathe;
      const typing = this.state === "Working" ? Math.sin(time * 14) * 0.12 : 0;
      this.arms.forEach((arm, i) => { arm.position.y = 1.1; arm.rotation.x = -1.05 + (i ? typing : -typing); });
      this.legs.forEach((leg) => { leg.position.set(leg.position.x, 0.58, 0.1); leg.rotation.x = -1.35; });
      return;
    }
    this.torso.position.y = breathe + Math.abs(swing) * 0.05;
    this.legs[0].rotation.x = swing; this.legs[1].rotation.x = -swing;
    this.arms[0].rotation.x = -swing; this.arms[1].rotation.x = swing;
  }
}

export function makeAgent(index) {
  const [name, job] = AGENTS[index] ?? [`Agent ${index + 1}`, "Has no job yet. Version 1 uses three agents."];
  const [x, z] = DESKS[index];
  return new Person({
    name, job, at: [x, z - 0.3], shirt: AGENT_COLORS[index], look: index + 3, seated: true,
    says: "I'm at my desk, but I'm not connected to a model yet. You'll be able to give me work once the engine is built.",
  });
}
