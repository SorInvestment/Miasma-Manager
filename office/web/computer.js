// The office computer: a full screen with everything the office can do.
import { PERMISSION, act, current, objective, review, state, thing, verdict } from './quest.js';
import { makeEditor } from './editor.js';

const $ = (id) => document.getElementById(id);
export function el(tag, text, props = {}) {
  return Object.assign(document.createElement(tag), { textContent: text, ...props });
}
const TABS = ['quests', 'project', 'team', 'portfolio', 'settings'];

let tab = 'quests';
let opened = null; // the id of the quest whose project is in the editor
let guided = null; // the id of the quest the player was last guided to here
let leave = () => {};
let unsaved = null;
let typed = []; // what the player has typed into the running game so far
let busy = false;
let hints = 0;

const project = () => state.quests.find((quest) => quest.id === opened);
const unpredicted = () => Boolean(project().predict && !project().prediction);
const send = (action, body) => act(action, body, opened);

const editor = makeEditor($('code'), () => {
  clearTimeout(unsaved);
  $('saved').textContent = 'Saving';
  unsaved = setTimeout(save, 600);
});

async function save() {
  clearTimeout(unsaved);
  if (unsaved === null) return;
  unsaved = null;
  try {
    await send('save', { code: editor.value });
    if (unsaved === null) $('saved').textContent = 'Saved';
  } catch (error) {
    $('saved').textContent = error.message;
  }
}

export function setLeave(callback) {
  leave = callback;
}

export function select(name) {
  tab = name;
  for (const id of TABS) {
    $(`p-${id}`).hidden = id !== name;
    $(`t-${id}`).setAttribute('aria-selected', id === name);
    $(`t-${id}`).tabIndex = id === name ? 0 : -1;
  }
  if (name !== 'portfolio') return;
  for (const quest of state.quests) if (quest.finished && !quest.shown) act('show', {}, quest.id).catch(() => {});
}

/** Put a quest's project in the editor. */
function load(id) {
  if (id === opened) return;
  save();
  if (opened) project().code = editor.value;
  opened = id;
  hints = 0;
  $('saved').textContent = '';
  editor.load(project().code);
  refresh();
  welcome();
}

/** Open a screen. 'project' is the current quest's project, and 'checks' also shows its last review. */
export function openComputer(name) {
  $('comp').hidden = false;
  const quest = current()?.started ? current() : state.quests.findLast((found) => found.started);
  const checks = name === 'checks';
  if (quest && (quest.id !== guided || checks || name === 'project')) load(quest.id);
  guided = quest?.id;
  if (checks && quest.review) showReview(quest.review);
  select(checks ? 'project' : name ?? tab);
  $(`t-${tab}`).focus();
}

export function closeComputer() {
  save();
  $('comp').hidden = true;
}

/* ---------- the panel under the editor ---------- */

function output(...parts) {
  $('out').replaceChildren(...parts);
  $('out').scrollTop = $('out').scrollHeight;
}

/** What the panel shows before anything has run. */
function welcome() {
  const quest = project();
  if (!unpredicted()) return output(el('p', `${quest.run} to see it here.`));
  const form = el('form', '', { className: 'row' }), input = el('input', '', { autocomplete: 'off', required: true });
  input.setAttribute('aria-label', 'Your prediction');
  form.append(input, el('button', 'Lock it in'));
  form.onsubmit = (event) => {
    event.preventDefault();
    withPermission(() => predict(input.value));
  };
  output(el('h4', 'Make your prediction'), el('p', quest.predict.question), form);
}

async function predict(guess) {
  const id = opened, { output: text, prediction } = await send('predict', { guess });
  if (opened !== id) return;
  const { right, actual } = prediction;
  output(el('pre', text), el('h4', right ? `You were right: ${actual}` : `You predicted ${prediction.guess}. It was ${actual}.`), el('p', project().predict.after));
}

/** Do one thing at a time, asking for permission before the first run. */
async function withPermission(job) {
  if (busy) return;
  if (!project().allowed) {
    const row = el('div', '', { className: 'row' });
    row.append(
      el('button', 'Allow for this project', { onclick: async () => { await send('allow').catch(problem); withPermission(job); } }),
      el('button', 'Not now', { className: 'plain', onclick: welcome }),
    );
    output(el('h4', 'Run your code?'), el('p', PERMISSION), row);
    row.firstChild.focus();
    return;
  }
  const id = opened;
  busy = $('play').disabled = $('review').disabled = true;
  clearTimeout(unsaved);
  unsaved = null;
  try {
    await job(); // this also saves the code
    if (unsaved === null) $('saved').textContent = 'Saved';
  } catch (error) {
    if (opened !== id) return;
    if (unpredicted()) {
      welcome();
      $('out').append(el('p', error.message));
    } else {
      $('saved').textContent = 'Not saved';
      problem(error);
    }
  }
  busy = $('play').disabled = $('review').disabled = false;
}
const problem = (error) => output(el('p', error.message));

// The game runs again from the start with everything typed so far, which looks the same as one long run.
async function play() {
  const id = opened, { output: text, waiting, stopped } = await send('run', { code: editor.value, typed });
  if (opened !== id) return;
  const screen = el('pre', text);
  if (!waiting) {
    const end = { time: 'Stopped: it was still running after 10 seconds.', output: 'Stopped: it printed too much.' }[stopped] ?? 'The program ended.';
    output(screen, el('p', end));
    return;
  }
  const form = el('form', ''), input = el('input', '', { autocomplete: 'off', spellcheck: false });
  input.setAttribute('aria-label', 'Type your answer and press Enter');
  form.append(input);
  form.onsubmit = (event) => {
    event.preventDefault();
    typed.push(input.value);
    withPermission(play);
  };
  screen.append(form);
  output(screen);
  input.focus();
}

function showReview(result) {
  const parts = [el('h4', `Reviewer: ${verdict(result)}`)];
  if (result.error) parts.push(el('pre', result.error));
  if (result.checks.length) {
    const list = el('ul', '');
    const failedFirst = result.checks.toSorted((a, b) => Boolean(b.problem) - Boolean(a.problem));
    for (const { name, problem: found } of failedFirst) {
      const row = el('li', '', { className: found ? 'failed' : 'passed' });
      row.append(el('b', found ? 'Failed' : 'Passed'), el('span', name));
      if (found) row.append(el(found.includes('\n') ? 'pre' : 'small', found));
      list.append(row);
    }
    parts.push(list);
  }
  if (result.history === false) parts.push(el('p', 'Git was not found, so this project has no history and later changes to it are not saved to its folder.'));
  if (result.earned) parts.splice(1, 0, el('p', `Your ${thing(project())} is now on the shelf in your office.`), el('button', 'Go and see it', { onclick: () => leave() }));
  output(...parts);
  $('out').scrollTop = 0;
}

/* ---------- drawing the tabs from saved progress ---------- */

function steps(quest) {
  const list = el('ul', '', { className: 'steps' });
  for (const [name, now] of quest.steps) {
    const row = el('li', '', { className: now.toLowerCase() });
    row.append(el('span', name), el('span', now));
    list.append(row);
  }
  return list;
}

async function take(quest) {
  if (!quest.started) await act('start', {}, quest.id);
  if ($('comp').hidden) return;
  load(quest.id);
  select('project');
  $('t-project').focus();
}

function card(quest, i) {
  const box = el('section', ''), button = el('button', quest.started ? 'Open the project' : 'Take the quest');
  const trouble = el('p', '');
  button.onclick = () => take(quest).catch((error) => (trouble.textContent = error.message));
  box.append(el('h3', quest.title));
  if (quest.locked) box.append(el('p', `Finish the ${thing(state.quests[i - 1])} first.`));
  else if (quest.finished) box.append(el('p', `Finished. You earned ${quest.xp} XP.`), button);
  else box.append(el('p', quest.goal), steps(quest), el('p', `Worth ${quest.xp} XP.`), button);
  box.append(trouble);
  return box;
}

function built(quest) {
  const box = el('section', ''), change = el('pre', '');
  for (const line of quest.change.split('\n')) {
    change.append(el('span', `${line.replace(/^@@ -(\d+).*/, 'Line $1')}\n`, { className: { '+': 'added', '-': 'removed' }[line[0]] ?? '' }));
  }
  box.append(
    el('h3', quest.title), el('p', 'A real project with its own folder. It runs without this app.'),
    el('h4', 'Where it is'), el('pre', quest.folder), el('h4', 'What you changed'), change,
    el('p', 'The rest of the code came with the quest.', { className: 'quiet' }),
  );
  return box;
}

export function refresh() {
  const finished = state.quests.filter((quest) => quest.finished), quest = project();
  $('xp').textContent = `${state.xp} XP`;
  $('quests').replaceChildren(...state.quests.map(card));
  $('built').replaceChildren(...finished.map(built));
  $('no-portfolio').hidden = finished.length > 0;
  $('no-project').hidden = Boolean(quest);
  $('project').hidden = !quest;
  if (!quest) return;
  const locked = unpredicted();
  editor.lock(locked);
  $('play').hidden = $('review').hidden = $('again').hidden = locked;
  $('locked').hidden = !locked;
  $('play').textContent = quest.run;
  $('title').textContent = quest.title;
  $('goal').textContent = quest.goal;
  $('goal-text').textContent = quest.played ? `Next: ${objective(quest).text}.` : quest.try;
  $('steps').replaceChildren(steps(quest));
  $('file').textContent = quest.file;
  $('hints').replaceChildren(...quest.hints.slice(0, hints).map((text) => el('li', text)));
  $('hint-more').hidden = locked || hints >= quest.hints.length;
  $('hint-more').textContent = hints ? 'Another hint' : 'Show a hint';
}

function hint() {
  hints++;
  refresh();
}

$('hint-more').onclick = hint;
$('take').onclick = () => select('quests');
$('play').onclick = () => {
  typed = [];
  withPermission(play);
};
$('review').onclick = () => withPermission(async () => {
  output(el('p', 'Running the checks'));
  const id = opened, result = await review(editor.value, id);
  if (opened === id) showReview(result);
});
$('again').onclick = () => editor.replace(project().start);
for (const id of TABS) $(`t-${id}`).onclick = () => select(id);
document.querySelector('[role=tablist]').onkeydown = (event) => {
  const step = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
  if (!step) return;
  select(TABS[(TABS.indexOf(tab) + step + TABS.length) % TABS.length]);
  $(`t-${tab}`).focus();
};
// Esc leaves the editor first, so the keyboard can always get out of it.
$('comp').onkeydown = (event) => {
  if (event.key !== 'Escape') return;
  event.stopPropagation();
  if (event.target.id === 'editor') $('play').focus();
  else leave();
};
