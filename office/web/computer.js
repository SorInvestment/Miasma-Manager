// The office computer: a full screen with everything the office can do.
import { PERMISSION, act, current, objective, review, state, verdict } from './quest.js';
import { makeEditor } from './editor.js';

const $ = (id) => document.getElementById(id);
export function el(tag, text, props = {}) {
  return Object.assign(document.createElement(tag), { textContent: text, ...props });
}
const TABS = ['quests', 'project', 'team', 'portfolio', 'settings'];

let tab = 'quests';
let leave = () => {};
let unsaved = null;
let typed = []; // what the player has typed into the running game so far
let busy = false;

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
    await act('save', { code: editor.value });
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
  if (name === 'portfolio' && current()?.finished && !current().shown) act('show').catch(() => {});
}

export function openComputer(name = tab) {
  $('comp').hidden = false;
  if (current()?.started && !editor.value) editor.load(current().code);
  select(name);
  $(`t-${name}`).focus();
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

/** Do one thing at a time, asking for permission before the first run. */
async function withPermission(job) {
  if (busy) return;
  if (!current().allowed) {
    const row = el('div', '', { className: 'row' });
    row.append(
      el('button', 'Allow for this project', { onclick: async () => { await act('allow').catch(problem); withPermission(job); } }),
      el('button', 'Not now', { className: 'plain', onclick: () => output(el('p', 'Nothing was run.')) }),
    );
    output(el('h4', 'Run your code?'), el('p', PERMISSION), row);
    row.firstChild.focus();
    return;
  }
  busy = $('play').disabled = $('review').disabled = true;
  clearTimeout(unsaved);
  unsaved = null;
  try {
    await job(); // this also saves the code
    if (unsaved === null) $('saved').textContent = 'Saved';
  } catch (error) {
    $('saved').textContent = 'Not saved';
    problem(error);
  }
  busy = $('play').disabled = $('review').disabled = false;
}
const problem = (error) => output(el('p', error.message));

// The game runs again from the start with everything typed so far, which looks the same as one long run.
async function play() {
  const { output: text, waiting, stopped } = await act('run', { code: editor.value, typed });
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
  if (result.earned) parts.splice(1, 0, el('p', 'Your quiz game is now on the shelf in your office.'), el('button', 'Go and see it', { onclick: () => leave() }));
  output(...parts);
  $('out').scrollTop = 0;
}

/* ---------- drawing the tabs from saved progress ---------- */

function steps(quest) {
  return quest.steps.map(([name, now]) => {
    const row = el('li', '', { className: now.toLowerCase() });
    row.append(el('span', name), el('span', now));
    return row;
  });
}

export function refresh() {
  const quest = current();
  if (!quest) return;
  $('xp').textContent = `${state.xp} XP`;
  for (const list of document.querySelectorAll('.steps')) list.replaceChildren(...steps(quest));
  for (const title of document.querySelectorAll('.title')) title.textContent = quest.started ? quest.title : 'New quest';
  $('job').textContent = quest.goal;
  $('worth').textContent = quest.finished ? `Finished. You earned ${quest.xp} XP.` : `Worth ${quest.xp} XP.`;
  $('take').textContent = quest.started ? 'Open the project' : 'Take the quest';
  $('no-project').hidden = quest.started;
  $('project').hidden = !quest.started;
  $('goal-text').textContent = quest.played ? `Next: ${objective(quest).text}.` : quest.try;
  $('file').textContent = quest.file;
  $('no-portfolio').hidden = Boolean(quest.finished);
  $('built').hidden = !quest.finished;
  if (quest.finished) {
    $('where').textContent = quest.folder;
    $('change').replaceChildren(...quest.change.split('\n').map((line) => el('span', `${line.replace(/^@@ -(\d+).*/, 'Line $1')}\n`, { className: { '+': 'added', '-': 'removed' }[line[0]] ?? '' })));
  }
}

let hints = 0;
function hint() {
  const all = current().hints;
  hints = Math.min(hints + 1, all.length);
  $('hints').replaceChildren(...all.slice(0, hints).map((text) => el('li', text)));
  $('hint-more').hidden = hints === all.length;
  $('hint-more').textContent = 'Another hint';
}

$('hint-more').onclick = hint;
$('take').onclick = $('take-2').onclick = async () => {
  if (!current().started) await act('start').catch(problem);
  if (!$('comp').hidden) openComputer('project');
};
$('play').onclick = () => {
  typed = [];
  withPermission(play);
};
$('review').onclick = () => withPermission(async () => {
  output(el('p', 'Running the checks'));
  showReview(await review(editor.value));
});
$('again').onclick = () => editor.replace(current().start);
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
