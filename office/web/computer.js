// The office computer: a full screen with everything the office can do.
import { PERMISSION, act, current, objective, review, state, thing, verdict } from './quest.js';
import { makeEditor } from './editor.js';

const $ = (id) => document.getElementById(id);
export function el(tag, text, props = {}) {
  return Object.assign(document.createElement(tag), { textContent: text, ...props });
}
const TABS = ['quests', 'project', 'build', 'team', 'portfolio', 'settings'];

let tab = 'quests';
let opened = null; // the id of the quest whose project is in the editor
let guided = null; // the id of the quest the player was last guided to here
let leave = () => {};
let unsaved = null;
let typed = []; // what the player has typed into the running game so far
let busy = false;
let hints = 0;

const project = () => state.quests.find((quest) => quest.id === opened);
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

export const selected = () => tab;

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
  if (quest.ready) output(el('p', `${quest.run} to see it here.`));
  else if (quest.predict) output(el('h4', 'Make your prediction'), el('p', quest.predict.question), form([['Your prediction']], 'Lock it in', ([guess]) => predict(guess)));
  else if (quest.proof) output(el('h4', `You broke it with a meeting from ${quest.proof.join(':00 to ')}:00`), ...why());
  else output(el('h4', 'Try to break the change'), el('p', quest.proposal.question), attempt());
}

/** A row of short answers. With one answer, the question above it is its label. */
function form(fields, action, job) {
  const row = el('form', '', { className: 'row' });
  const inputs = fields.map(([name, props]) => Object.assign(el('input', '', { autocomplete: 'off', required: true, ariaLabel: name }), props));
  inputs.forEach((input, i) => row.append(...(inputs.length > 1 ? [el('span', fields[i][0])] : []), input));
  row.append(el('button', action));
  row.onsubmit = (event) => {
    event.preventDefault();
    withPermission(() => job(inputs.map((input) => input.value)));
  };
  return row;
}
const attempt = () => form(project().proposal.fields.map((name) => [name, { type: 'number', min: 0, max: 24 }]), 'Try it', prove);

async function prove(typed) {
  const id = opened, { output: text, proved, message } = await send('prove', { typed });
  if (opened !== id) return;
  output(el('pre', text), el('h4', message), ...(proved ? why() : [attempt()]));
  $('out').querySelector('input, textarea').focus();
}

/** Ask the player to explain the problem before the editor unlocks. */
function why() {
  const box = el('textarea', '', { rows: 2, maxLength: 600, required: true }), row = el('form', ''), trouble = el('p', '');
  box.setAttribute('aria-label', 'Your explanation');
  row.append(box, el('button', 'Save and unlock the editor'), trouble);
  row.onsubmit = async (event) => {
    event.preventDefault();
    const id = opened;
    try {
      await send('explain', { why: box.value });
      if (opened !== id) return;
      hints = 0;
      refresh();
      output(el('h4', 'Now fix it'), el('p', project().proposal.after));
      $('editor').focus();
    } catch (error) {
      trouble.textContent = error.message;
    }
  };
  return [el('p', project().proposal.ask), row];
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
    if (!project().ready) {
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
  const input = typing(screen, (line) => {
    typed.push(line);
    withPermission(play);
  });
  output(screen);
  input.focus();
}

/** Add a place to type at the end of a program's screen. */
export function typing(screen, done) {
  const form = el('form', ''), input = el('input', '', { autocomplete: 'off', spellcheck: false });
  input.setAttribute('aria-label', 'Type your answer and press Enter');
  form.append(input);
  form.onsubmit = (event) => {
    event.preventDefault();
    done(input.value);
  };
  screen.append(form);
  return input;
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

export const marked = (diff) => diff.split('\n').map((line) => el('span', `${line.replace(/^@@ -(\d+).*/, 'Line $1')}\n`, { className: { '+': 'added', '-': 'removed' }[line[0]] ?? '' }));

function built(quest) {
  const box = el('section', ''), change = el('pre', '');
  change.append(...marked(quest.change));
  box.append(
    el('h3', quest.title), el('p', 'A real project with its own folder. It runs without this app.'),
    el('h4', 'Where it is'), el('pre', quest.folder), ...(quest.why ? [el('h4', 'The problem, in your words'), el('p', quest.why)] : []),
    el('h4', 'What you changed'), change,
    el('p', 'The rest of the code came with the quest.', { className: 'quiet' }),
  );
  return box;
}

export function refresh() {
  const finished = state.quests.filter((quest) => quest.finished), quest = project();
  $('xp').textContent = `${state.xp} XP`;
  $('quests').replaceChildren(...state.quests.map(card));
  $('built').replaceChildren(...finished.map(built));
  $('no-portfolio').hidden = finished.length > 0 || Boolean(state.team?.projects.some((made) => made.done));
  $('no-project').hidden = Boolean(quest);
  $('project').hidden = !quest;
  if (!quest) return;
  const locked = !quest.ready, reading = locked && quest.proposal, tips = reading ? quest.proposal.hints : quest.hints;
  editor.lock(locked);
  $('code').hidden = Boolean(reading);
  $('diff').hidden = !reading;
  $('diff').parentElement.classList.toggle('reading', Boolean(reading));
  if (reading) $('diff').replaceChildren(...marked(quest.proposal.diff).slice(1));
  $('play').hidden = $('review').hidden = $('again').hidden = locked;
  $('locked').hidden = !locked;
  $('locked').textContent = `The editor unlocks after your ${reading ? 'explanation' : 'prediction'}.`;
  $('play').textContent = quest.run;
  $('title').textContent = quest.title;
  $('goal').textContent = quest.goal;
  $('goal-text').textContent = quest.played ? `Next: ${objective(quest).text}.` : quest.try;
  $('steps').replaceChildren(steps(quest));
  $('file').textContent = reading ? `${quest.file}: ${quest.proposal.title}` : quest.file;
  $('hints').replaceChildren(...tips.slice(0, hints).map((text) => el('li', text)));
  $('hint-more').hidden = Boolean(locked && !reading) || hints >= tips.length || Boolean(reading && quest.proof);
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
