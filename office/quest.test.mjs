import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { color, indent } from "./web/editor.js";
import { objective, pick, reviewer, secretary, status, verdict } from "./web/quest.js";

const NEW = { title: "Quiz game", task: "Fix it.", next: { try: "Play it", fix: "Find the bug" }, ready: true, offer: "Can you fix it?", xp: 100, started: false, played: false, reviews: 0, review: null, finished: null, shown: false };
const quest = (changes) => ({ ...NEW, ...changes });
const FAILED = { approved: false, earned: 0, error: null, checks: [{ name: "a", problem: null }, { name: "b", problem: "It broke." }] };
const PASSED = { approved: true, earned: 100, error: null, checks: [{ name: "a", problem: null }, { name: "b", problem: null }] };

test("there is always one clear next step", () => {
  const at = (changes) => objective(quest(changes)).at;
  assert.equal(at({}), "secretary");
  assert.equal(at({ started: true }), "desk");
  assert.equal(objective(quest({ started: true })).text, "Play it");
  assert.match(objective(quest({ started: true, played: true })).text, /Find the bug/);
  assert.match(objective(quest({ started: true, played: true, review: FAILED })).text, /sent it back/);
  assert.equal(at({ started: true, finished: "2027-01-02" }), "shelf");
  assert.equal(at({ started: true, finished: "2027-01-02", shown: true }), undefined);
});

test("the player is guided to one quest at a time", () => {
  const done = { started: true, finished: "2027-01-02" };
  const quests = (first, second) => [quest({ id: 1, ...first }), quest({ id: 2, title: "Lunch splitter", ...second })];
  const at = (first, second) => pick(quests(first, second)).id;
  assert.equal(at({}, {}), 1);
  assert.equal(at({ started: true }, {}), 1);
  assert.equal(at(done, {}), 1); // the shelf comes first
  assert.equal(at(done, { started: true }), 2);
  assert.equal(at({ ...done, shown: true }, {}), 2);
  assert.equal(at({ ...done, shown: true }, { ...done, shown: true }), 2);
});

test("the Secretary offers the next job and remembers the last one", async () => {
  const quests = [quest({ started: true, finished: "2027-01-02" }), quest({ title: "Lunch splitter", offer: "Another job." })];
  const early = secretary(quests, 100);
  assert.match(early.say, /another job when you are ready/);
  assert.equal(early.choices.find(([label]) => label === "What is the job?")[1]().say, "Another job.");
  quests[0].shown = true;
  const next = secretary(quests, 100);
  assert.equal(next.say, "Another job.");
  assert.match(next.choices.find(([label]) => label === "What have I finished?")[1], /quiz game on January 2, 2027. You have 100 XP/);
});

test("the Reviewer waits until the editor is unlocked", () => {
  const found = quest({ started: true, ready: false });
  assert.equal(reviewer(found).say, "Play it first. Then I can check your work.");
  assert.equal(reviewer({ ...found, ready: true }).choices[0][0], "Check my work");
});

test("three finished quests read as a list", () => {
  const quests = ["Quiz game", "Lunch splitter", "Room booker"].map((title) => quest({ title, started: true, finished: "2027-01-02", shown: true }));
  assert.match(secretary(quests, 450).say, /the quiz game on January 2, 2027, the lunch splitter on January 2, 2027, and the room booker on/);
  assert.match(objective(pick(quests)).text, /finished every quest/);
});

test("verdicts come from the checks", () => {
  assert.equal(verdict(FAILED), "Not yet. 1 of 2 checks passed.");
  assert.equal(verdict(PASSED), "Approved. All 2 checks passed. You earned 100 XP.");
  assert.doesNotMatch(verdict({ ...PASSED, earned: 0 }), /XP/);
  assert.match(verdict({ approved: false, earned: 0, error: "SyntaxError", checks: [] }), /error/);
});

test("the Secretary answers only from records", () => {
  const reply = (found, question) => secretary([found], 100).choices.find(([label]) => label === question)[1];
  assert.match(reply(quest({ started: true }), "How is it going?"), /don't have a record/);
  assert.match(reply(quest({ started: true, reviews: 2, review: FAILED }), "How is it going?"), /2 times.*1 of 2/);
  assert.match(secretary([quest({ started: true, finished: "2027-01-02", reviews: 1 })], 100).say, /January 2, 2027.*100 XP.*last quest for now/);
});

test("the Reviewer needs a project and permission first", () => {
  assert.equal(reviewer(quest({})).choices.length, 0);
  const [[label, ask]] = reviewer(quest({ started: true, allowed: false })).choices;
  assert.equal(label, "Check my work");
  assert.match(ask().say, /not in a sandbox/);
});

test("characters without a job say so", () => {
  assert.equal(status("builder", quest({})), "Not connected");
  assert.equal(status("secretary", quest({})), "Has a quest");
  assert.equal(status("reviewer", quest({})), "Idle");
});

test("coloring never changes the code", () => {
  const start = readFileSync(new URL("./quests/quiz/start.py", import.meta.url), "utf8");
  for (const code of [start, "", "x = 'a # b' # c\n", '"unfinished', "<b>&amp;</b>"]) {
    assert.equal(color(code).map(([, part]) => part).join(""), code);
  }
  assert.deepEqual(color("def f(1)"), [["word", "def"], ["", " "], ["name", "f"], ["", "("], ["number", "1"], ["", ")"]]);
});

test("Enter keeps the indent and goes deeper after a colon", () => {
  assert.equal(indent("    x = 1"), "    ");
  assert.equal(indent("    if x:"), "        ");
  assert.equal(indent("if x:  # why"), "    ");
  assert.equal(indent(""), "");
});
