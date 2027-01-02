import assert from "node:assert/strict";
import test from "node:test";
import { state } from "./web/quest.js";
import { agentSays, managerSays, news, now, openTask, reviewerSays, roadmap, status, verdict } from "./web/team.js";

const IDLE = { builder: "idle", fixer: "idle", upgrader: "idle", manager: "idle", reviewer: "idle" };
const PASSED = { verdict: "passed", checks: [{ name: "a", problem: null }], still: 1 };
const ASKS = { verdict: "failed", asks: true, checks: [{ name: "a", problem: "no", earlier: true }], still: 1 };
const task = (state, changes) => ({ id: 1, title: "Add", agent: "builder", state, draft: null, report: PASSED, ...changes });
const OPEN = ["waiting", "needs you", "stopped", "working", "fixing", "in review"];
const numbered = (project) => {
  const tasks = (project.tasks ?? []).map((one, i) => ({ ...one, id: i + 1 }));
  return { ...project, tasks, current: tasks.find((one) => OPEN.includes(one.state))?.id };
};
const team = (project, busy = null) => ({ busy, open: { title: "Calc", plan: "x", approved: true, allowed: true, draft: null, tasks: [], people: IDLE, history: [{ who: "Builder", text: "Started: Add" }], ...numbered(project) } });
const text = (project) => now(team(project))?.text;

test("the player always knows what is next in a project", () => {
  assert.equal(now({ open: null }), null);
  assert.equal(text({ plan: null, approved: false }), "Tell the Manager your idea");
  assert.equal(text({ approved: false }), "Read the plan");
  assert.equal(text({}), "Ask the Manager for the steps");
  assert.equal(text({ draft: { steps: [] } }), "Read the steps");
  assert.equal(text({ allowed: false, tasks: [task("waiting")] }), "Decide whether the team may run code");
  assert.equal(text({ tasks: [task("done"), task("waiting", { title: "Ask" })] }), "Start the next step: Ask");
  assert.equal(text({ tasks: [task("needs you")] }), "Read the Builder's change");
  assert.equal(text({ tasks: [task("stopped", { agent: "fixer" })] }), "The Fixer is stuck and needs your help");
  assert.equal(text({ tasks: [task("stopped", { report: ASKS })] }), "Decide whether the new way is right");
  assert.equal(text({ tasks: [task("needs you", { draft: { why: "x" } })] }), "Read the new check");
  assert.equal(text({ tasks: ["done", "kept", "rejected", "skipped", "undone"].map((state) => task(state)) }), undefined);
});

test("the page that a project starts from is not work", () => {
  const start = { ...task("start"), title: "The page it starts from", agent: "manager" };
  assert.equal(text({ tasks: [start] }), "Ask the Manager for the steps");
  assert.equal(text({ tasks: [start], draft: { steps: [] } }), "Read the steps");
  assert.equal(text({ tasks: [start, task("waiting", { title: "Note" })] }), "Start the next step: Note");
  assert.deepEqual(roadmap(team({ tasks: [start] }).open)[0], ["Make a plan", "Done"]);
  assert.equal(roadmap(team({ tasks: [start, task("done")] }).open), null);
});

test("the marker points at the one the player should talk to", () => {
  const who = (project) => now(team(project)).who;
  assert.equal(who({ approved: false }), "manager");
  assert.equal(who({ tasks: [task("needs you", { agent: "upgrader" })] }), "upgrader");
  assert.deepEqual(now(team({}, { text: "" })), { who: "builder", text: "Builder: Add", busy: true });
});

test("a state is only shown if it is real", () => {
  const shown = (id, people) => status(id, null, team({ people: { ...IDLE, ...people } }));
  assert.equal(shown("builder", {}), "Idle");
  assert.equal(shown("builder", { builder: "fixing" }), "Fixing");
  assert.equal(shown("builder", { builder: "needs you" }), "Needs you");
  assert.equal(shown("reviewer", { reviewer: "in review" }), "Reviewing");
  assert.equal(status("manager", null, null), "Idle");
  assert.equal(status("agent-4", null, team({})), "No job yet");
  assert.equal(status("secretary", { started: false }), "Has a quest");
  assert.equal(status("secretary", { started: true }), "Idle");
  state.reviewing = true;
  assert.equal(shown("reviewer", {}), "Reviewing");
  state.reviewing = false;
});

test("a verdict never says more than the checks do", () => {
  const failed = { verdict: "failed", checks: [{ problem: "no" }, { problem: null }], still: 3 };
  assert.equal(verdict(PASSED), "Both checks passed.");
  assert.equal(verdict({ ...PASSED, still: 0 }), "The check passed.");
  assert.equal(verdict(failed), "1 of 5 checks failed.");
  assert.equal(verdict({ verdict: "not tested", checks: [], still: 0 }), "Not tested. This step has no checks.");
  assert.equal(verdict({ verdict: "failed", checks: [], still: 0 }), "It did not pass.");
  assert.equal(verdict({ ...PASSED, verdict: "failed" }), "It did not pass.");
  assert.equal(verdict({ ...PASSED, checks: [...PASSED.checks, { outdated: true }, { replaced: 2 }] }), "Both checks passed.");
});

test("the Manager talks about the real project", () => {
  const opened = [], open = (...where) => opened.push(where);
  const empty = managerSays({ open: null }, open);
  assert.match(empty.say, /nobody starts before you approve/);
  empty.choices[0][1]();
  assert.deepEqual(opened, [["build", "new"]]);
  assert.match(managerSays(team({ approved: false }), open).say, /Calc is waiting for you. Read the plan\.$/);
  assert.match(managerSays(team({}, { text: "" }), open).say, /working on Calc. Builder: Add\. The others wait/);
  assert.equal(managerSays(team({}, { text: "" }), open).choices.length, 1); // no new idea while someone works
  assert.match(managerSays(team({ tasks: [task("done")] }), open).say, /1 step is done and tested/);
  assert.match(managerSays(team({ tasks: [task("done"), task("done")] }), open).say, /2 steps are done and tested/);
  assert.match(managerSays(team({ tasks: [task("kept")] }), open).say, /^Calc has nothing waiting\. Do you/);
});

test("an agent talks about its own step", () => {
  const says = (id, word, tasks) => agentSays(id, team({ people: { ...IDLE, [id]: word }, tasks }), () => {}).say;
  assert.match(says("fixer", "idle", []), /find and repair bugs. I have nothing to do/);
  assert.match(says("builder", "working", [task("working")]), /working on this step: Add/);
  assert.match(says("builder", "needs you", [task("needs you")]), /finished this step: Add/);
  assert.match(says("builder", "needs you", [task("stopped")]), /stuck on this step: Add/);
  assert.match(says("builder", "needs you", [task("stopped", { report: ASKS })]), /finished this step: Add\. But something .* Is that right\?/);
  assert.match(says("upgrader", "waiting", [task("needs you"), task("waiting", { agent: "upgrader", title: "Menu" })]), /waiting for my turn. My next step is: Menu/);
});

test("the Reviewer only talks about work it has tested", () => {
  const says = (tasks) => reviewerSays(team({ tasks }), () => {});
  assert.equal(reviewerSays(null), null);
  assert.equal(says([]), null);
  assert.equal(says([task("waiting", { report: null })]), null);
  assert.match(says([task("needs you")]).say, /I tested the Builder's work. Both checks passed. Read the change yourself/);
  assert.match(says([task("stopped", { report: ASKS })]).say, /^I tested the Builder's work\. Something from an earlier step is different now/);
  assert.match(says([task("in review", { report: null })]).say, /testing the Builder's work now/);
});

test("the Secretary reads from the records", () => {
  assert.match(news({ open: null }), /don't have a record of any project/);
  assert.equal(news(team({}, { text: "" })), "Calc is being worked on. The last thing on record is from the Builder: Started: Add");
  assert.match(news(team({ approved: false })), /^Calc is waiting for you\./);
  assert.match(news(team({ tasks: [task("done")] })), /^Calc has nothing waiting\./);
});

test("the board shows where a project stands", () => {
  const board = (project) => roadmap(team(project).open);
  assert.deepEqual(board({ approved: false }).map(([, word]) => word), ["Next", "Later", "Later"]);
  assert.deepEqual(board({}).map(([, word]) => word), ["Done", "Next", "Later"]);
  assert.equal(board({ tasks: [task("done"), task("undone")] }), null);
  assert.equal(board({ tasks: [task("done")], draft: { steps: [] } })[1][1], "Next"); // steps for a change to a finished project
  const names = (states) => board({ tasks: states.map((state, i) => task(state, { title: i })) }).map(([title]) => title);
  assert.deepEqual(names(["waiting", "waiting"]), [0, 1]);
  assert.deepEqual(names(["done", "done", "done", "working", "waiting", "waiting"]), [2, 3, 4, 5]);
  assert.deepEqual(names(["done", "done", "done", "done", "done", "needs you"]), [2, 3, 4, 5]);
});

test("the engine says which step counts", () => {
  const tasks = [task("stopped"), task("needs you", { id: 3, title: "Ask" }), task("waiting", { id: 4 })];
  assert.equal(openTask({ tasks, current: 3 }).title, "Ask");
  assert.equal(openTask({ tasks: [task("skipped")], current: null }), undefined);
});

test("a plan with more parts is not finished after the first one", () => {
  const part = { features: ["Shops"], number: 2, of: 3 };
  assert.equal(text({ tasks: [task("done")], part }), "Plan the next part");
  assert.equal(text({ tasks: [task("start")], part: { ...part, number: 1 } }), "Ask the Manager for the steps");
});
