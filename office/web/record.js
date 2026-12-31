// The Team screen: who is here, and everything on record about each of them.
import { button, clock, group, row } from './build.js';
import { el, select } from './computer.js';
import { state } from './quest.js';
import { JOBS, NAMES, STATES, send, status } from './team.js';

const $ = (id) => document.getElementById(id);
const TASKS = { ...JOBS, manager: 'I turn ideas into plans, and plans into steps with checks.', reviewer: 'I run the checks and compare what an agent says with what it did. I am plain code, not AI.' };
let reading = null; // the id of the member on the screen

/** Every task an agent has worked on, with its answers word for word. */
function task({ title, project, state: at, tries, model, answers }) {
  const box = el('details', '');
  box.append(
    el('summary', `${project}: ${title}`),
    el('p', `${STATES[at]}. ${tries === 1 ? '1 answer' : `${tries} answers`} from ${model}.`),
    ...answers.flatMap((answer, i) => [el('h4', `Answer ${i + 1}, ${clock(Math.round(answer.seconds))}`), el('pre', answer.text, { className: 'dark' })]),
  );
  return box;
}

export async function showRecord(id) {
  reading = id;
  let parts;
  if (id in JOBS) {
    const record = (await send('agent', { agent: id })).record.filter((found) => found.model);
    parts = record.length ? record.map(task) : [el('p', "I don't have a record of any work yet.")];
  } else {
    const events = (state.team.open?.history ?? []).filter((event) => event.who === NAMES[id]);
    parts = events.length ? [group('ul', 'dots', ...events.map((event) => el('li', event.text)))] : [el('p', "I don't have a record of any work yet.")];
  }
  if (reading !== id) return;
  $('record').replaceChildren(
    el('h3', NAMES[id], { tabIndex: -1 }), el('p', TASKS[id]),
    row(button('Back to the team', () => close()), button('See the project', () => select('build'), 'plain')),
    el('h4', id in JOBS ? 'My work, newest first' : 'In this project, newest first'), ...parts,
  );
  $('record').hidden = false;
  $('everyone').hidden = true;
  $('record').firstChild.focus();
}

export function close() {
  reading = null;
  $('record').hidden = true;
  $('everyone').hidden = false;
}

let shown = '';
export function drawTeam(people, quest) {
  const key = JSON.stringify([state.team?.model, people.map(({ id }) => status(id, quest, state.team))]);
  if (key === shown) return;
  shown = key;
  $('team').replaceChildren(...people.map(({ id, name }) => group('li', '', id in NAMES ? button(name, () => showRecord(id)) : el('span', name), el('span', status(id, quest, state.team)))));
  $('sharing').textContent = state.team ? `The Manager and the agents share one AI model, ${state.team.model}, so they take turns.` : '';
}
