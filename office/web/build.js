// The Build screen: one project from idea to finished. The AI team does the work, and the player decides.
import { el, marked, select, typing } from './computer.js';
import { picker, usePage } from './page-project.js';
import { state } from './quest.js';
import { NAMES, STATES, begun, openTask, send, verdict } from './team.js';

const $ = (id) => document.getElementById(id);
export const clock = (seconds) => `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;
export const words = (text) => text.split(/\s+/).filter(Boolean).length;

let fresh = false; // the player is starting a new project
let chosen = null; // the id of an earlier step the player is looking at
let shown = ''; // what the screen was drawn from
let last = ''; // what the player typed last, in case the team could not answer
let clicked = false;

export const project = () => state.team.open;
export const tell = (action, body = {}) => {
  last = body.text ?? '';
  return send(action, { project: project().name, ...body });
};

/* ---------- small parts ---------- */

/** Do one thing at a time. If it can't be done, say why next to the button that was used. */
export async function run(job, place) {
  if (clicked) return;
  clicked = true;
  place.querySelector('.trouble')?.remove();
  try {
    await job();
  } catch (error) {
    place.append(el('p', error.message, { className: 'trouble', role: 'alert' }));
  }
  clicked = false;
}

export function button(label, job, className = '') {
  const node = el('button', label, { type: 'button', className });
  node.onclick = () => run(job, node.parentElement);
  return node;
}

/** For something that can't be taken back: the first click only asks. */
function careful(label, sure, job) {
  const node = button(label, () => (node.textContent === sure ? job() : (node.textContent = sure)), 'plain');
  node.onblur = () => (node.textContent = label);
  return node;
}

export function group(tag, className, ...parts) {
  const box = el(tag, '', { className });
  box.append(...parts);
  return box;
}
export const row = (...parts) => group('div', 'row', ...parts);
/** The main choices. They stay in view while the player reads. */
const choices = (...buttons) => group('div', 'row decide', ...buttons);
const list = (items, className = 'dots') => group('ul', className, ...items.map((item) => el('li', item)));

/** A question the player answers in their own words, or a text to correct. */
function askFor(question, action, job, className = 'plain', text = null) {
  const box = el('textarea', '', { rows: text ? text.split('\n').length + 1 : 2, required: true, maxLength: 3000, value: text ?? (state.team.trouble ? last : '') });
  if (text) Object.assign(box, { className: 'code', spellcheck: false, wrap: 'off' });
  const form = group('form', 'ask', group('label', '', question, box), el('button', action, { className }));
  form.onsubmit = (event) => {
    event.preventDefault();
    run(() => job(box.value), form);
  };
  return form;
}

const PICKS = /^\(The computer picks .+\)$/im;

/** What a person types is marked with < and >, so color it instead. What the computer picks is only there to read. */
const colored = (text) => text.split(/(<[^<>\n]*>|^\(The computer picks .+\)$)/im).map((part) => {
  if (/^<.*>$/.test(part)) return el('span', part.slice(1, -1) || '(just Enter)', { className: 'typed' });
  return PICKS.test(part) ? el('span', part, { className: 'aside' }) : part;
});

/** A program's screen. Next to another one, the lines that the other doesn't have stand out. */
function screen(text, other = text) {
  const box = el('pre', '', { className: 'dark' }), same = other.split('\n');
  text.split('\n').forEach((line, i) => box.append(i ? '\n' : '', ...(same.includes(line) ? colored(line) : [group('mark', '', ...colored(line))])));
  return box;
}

/** The Manager's plan: headings, bullets, and paragraphs. */
function paper(plan) {
  const parts = [];
  for (const line of plan.replaceAll('**', '').split('\n')) {
    const [, heading, bullet, text] = line.match(/^#+\s*(.+)|^\s*(?:[-*]|\d+\.)\s+(.+)|^\s*(\S.*)/) ?? [];
    if (heading) parts.push(el('h4', heading));
    else if (bullet && parts.at(-1)?.tagName === 'UL') parts.at(-1).append(el('li', bullet));
    else if (bullet) parts.push(list([bullet]));
    else if (text) parts.push(el('p', text));
  }
  return parts;
}

/** The exact change, file by file. */
function difference(diff) {
  const box = el('pre', '', { className: 'dark diff', tabIndex: 0 });
  box.setAttribute('aria-label', 'The change. Lines starting with a plus were added, and lines starting with a minus were removed.');
  for (const line of diff.split('\n')) {
    if (line.startsWith('+++ after/')) box.append(el('b', line.slice(10)));
    else if (!line.startsWith('--- before/') && !line.startsWith('@@ -0,0')) box.append(...marked(line));
  }
  return box;
}

/** Who does a step, and in which files. A page always has the same ones. */
const by = ({ agent, files }) => (project().page ? NAMES[agent] : `${NAMES[agent]}, ${files.join(' and ')}`);

/** What a step is about, with the sample screen or the checks that decide whether it is done. */
function about(step) {
  const parts = [el('p', step.goal, { className: 'goal' })];
  const done = step.differs
    ? 'This program is different every time, so this screen is only an example. The step is done when the program runs without an error. Then you decide whether it is right.'
    : 'It is done when the real program shows these lines.';
  const luck = PICKS.test(step.screen) ? ' The line in parentheses only tells you what the computer picks.' : '';
  if (step.screen) parts.push(el('p', `${done} What you type is yellow.${luck}`), screen(step.screen));
  else if (step.checks.length) parts.push(el('p', 'It is done when:'), list(step.checks));
  return parts;
}

/** The program or the page, to use before deciding. */
const tryIt = () => (!project().program ? [] : project().page ? usePage() : trying());

/** The real program, to use before deciding. It runs again from the start with everything typed so far, which looks the same as one long run. */
function trying() {
  const box = el('div', '', { className: 'dark try', ariaLive: 'polite' });
  let typed, luck;
  const start = () => {
    typed = [];
    luck = Math.floor(Math.random() * 1e9);
    return play();
  };
  const play = async () => {
    const { tried } = await tell('try_out', { typed, seed: luck });
    const text = screen(tried.screen);
    box.replaceChildren(text);
    if (tried.waiting) {
      typing(text, (line) => {
        typed.push(line);
        run(play, box);
      }).focus();
      return;
    }
    if (tried.problem) box.append(el('pre', tried.problem));
    box.append(el('p', 'The program ended.'), button('Try it again', start, 'plain'));
  };
  box.append(button(`Try ${project().program}`, start, 'plain'));
  return [el('h4', 'Try it yourself'), el('p', 'This is the real program. It starts with nothing saved each time, and it skips any waiting.'), box];
}

/* ---------- a review ---------- */

function review(task, wrong) {
  const { report } = task, who = NAMES[task.agent], parts = [el('h4', `Reviewer: ${verdict(report)}`)];
  const rows = report.checks.map((check, i) => {
    const from = check.outdated ? ' (from an earlier step). It failed before this change too.' : check.earlier ? ' (from an earlier step)' : '';
    const word = check.outdated ? 'Left out' : check.replaced ? 'Replaced' : check.problem ? 'Failed' : 'Passed';
    const item = group('li', check.problem ? 'failed' : '', el('b', word), el('span', `${check.name}${from}`));
    if (check.problem) item.append(el('pre', check.problem));
    if (check.screen && !check.problem) item.append(el('p', 'This is what it showed. It is different every time, so only you can say whether it is right.'));
    // Checks of one screen share the picture, so show it once.
    if (check.screen && !report.checks.slice(i + 1).some((next) => next.screen === check.screen)) item.append(screen(check.screen));
    if (check.problem && wrong && !check.always) item.append(row(button(`This check is ${check.earlier ? 'out of date' : 'wrong'}. Remove it`, () => tell('wrong', { task: task.id, check: check.number }), 'plain')));
    return item;
  });
  if (report.still) rows.push(group('li', 'passed', el('b', 'Passed'), el('span', `${report.still} more from earlier steps`)));
  if (rows.length) parts.push(group('ul', 'checks', ...rows));
  if (report.verdict === 'failed' && !report.checks.some((check) => check.problem)) parts.push(...report.problems.map((text) => el('p', text)));
  if (report.checks.some((check) => check.suspect)) parts.push(el('p', 'A check failed every time, so the check itself may be wrong. Read it: is that really what you want? If not, remove it.', { className: 'warning' }));
  return { parts, after: changed(report, who) };
}

function changed(report, who) {
  const { changes } = report;
  const lines = [
    ['Added', changes.added], ['Changed', changes.changed], ['Removed', changes.removed], ['Also', changes.other],
    ['Not tested by any check', report.untested], [`The ${who} left this out, so the old version was kept`, report.kept ?? []],
  ].filter(([, names]) => names.length);
  const parts = [el('h4', 'What changed')];
  if (report.difference) parts.push(...(lines.length ? [list(lines.map(([word, names]) => `${word}: ${names.join(', ')}`))] : []), difference(report.difference));
  else parts.push(el('p', 'No files changed.'));
  if (report.claim) parts.push(el('h4', `What the ${who} says (not verified)`), el('p', report.claim, { className: 'goal' }));
  if (report.false_claims.length) parts.push(el('p', `Careful: it says it worked on ${report.false_claims.join(', ')}, but the change above does not.`, { className: 'warning' }));
  return parts;
}

/* ---------- one screen for each moment ---------- */

function idea() {
  const title = el('input', '', { required: true, maxLength: 40, autocomplete: 'off' });
  const form = askFor('What should it do?', 'Ask the Manager for a plan', async (text) => {
    last = text;
    fresh = false;
    await send('new', { title: title.value, text }).catch((error) => {
      fresh = true;
      throw error;
    });
  }, '');
  form.prepend(group('label', '', 'Name', title));
  return [
    el('h3', 'What do you want to build?', { tabIndex: -1 }),
    el('p', 'Describe a small Python program that asks questions and shows answers in a terminal window, or a page for your browser: a list that you fill in, a page for your bank file, a website, or a game. The Manager writes a plan, and nobody starts before you approve it.'),
    form,
  ];
}

const first = () => [askFor('What should it do?', 'Ask the Manager for a plan', (text) => tell('plan', { text }), '')];

/** Where the project will run. The Manager suggests one, and the player decides. */
const runs = () => {
  const { [project().start]: now, ...others } = state.team.starts;
  const other = group('select', '', ...Object.entries(others).map(([value, { title }]) => el('option', title, { value })));
  return [
    ...(project().page ? [el('p', `It runs as a page in your browser. It starts from ${now.title}, which works already:`), list(now.already), ...(now.careful ? [el('p', `Before you start: ${now.careful}`, { className: 'warning' })] : [])] : [el('p', 'It runs in a terminal window, in Python.')]),
    group('div', 'ask', group('label', '', 'Start from something else', other)), row(button('Switch to this', () => tell('switch', { start: other.value }), 'plain')),
  ];
};

const plan = () => [
  group('div', 'paper', ...paper(project().plan)),
  ...(project().lost.length ? [el('p', 'You said this, but not all of it is in the plan. If it matters, say so again below.', { className: 'warning' }), list(project().lost)] : []),
  el('h4', 'Where it runs'), ...runs(),
  ...(project().problems.length ? [el('p', "This plan can't be used yet.", { className: 'warning' }), list(project().problems)] : []),
  ...(project().problems.length ? [] : [choices(button('Approve the plan', () => tell('approve')))]),
  askFor('What should change?', 'Change the plan', (text) => tell('plan', { text })),
];

const planned = () => [
  el('p', 'You approved the plan. Next, the Manager splits it into steps.'),
  choices(button('Ask for the steps', () => tell('steps'))),
  askFor('Or change the plan first', 'Change the plan', (text) => tell('plan', { text })),
  ...(project().page ? tryIt() : []),
];

function steps({ steps: drafted, problems }) {
  const cards = drafted.map((step, i) => {
    const more = el('details', '', { open: project().page && !step.checks.length });
    more.append(
      el('summary', drafted.length > 1 ? 'Change it or leave it out' : 'Change it'),
      project().page ? picker('Pick how to check it', { step: i + 1 }) : askFor(step.screen ? 'Correct it yourself. Put what the person types between < and >' : 'Correct it yourself, with one check on each line', 'Save my version', (text) => tell('rewrite', { step: i + 1, text }), '', step.screen || step.checks.join('\n')),
      askFor('Or say what should change', 'Ask the Manager to change it', (text) => tell('change', { step: i + 1, text })),
    );
    if (drafted.length > 1) more.append(row(careful('Leave this step out', 'Really leave it out?', () => tell('drop', { step: i + 1 }))));
    return group('section', 'step', el('h4', `${i + 1}. ${step.title}`), el('p', by(step), { className: 'quiet' }), ...about(step), more);
  });
  return [
    el('p', `Read the ${project().page ? 'checks. The AI picked them' : 'samples and the checks. The AI worked them out'}, and it can be wrong. The agents are judged by them.`, { className: 'warning' }),
    ...cards,
    ...(problems.length ? [el('p', project().page && drafted.some((step) => !step.checks.length) ? 'The Manager found no way to test a step. Pick one yourself in the list above, or let the Manager try again.' : "These steps can't be used yet.", { className: 'warning' }), list(problems)] : []),
    ...(!problems.length && project().allowed && aloneSteps(drafted) ? [night(aloneSteps(drafted))] : []),
    choices(
      problems.length ? button('Try again', () => tell('steps')) : button('Approve the steps', () => tell('build')),
      ...(!problems.length && project().allowed && aloneSteps(drafted) ? [button('Approve, and work without me', () => tell('build', { alone: true }), 'plain')] : []),
      ...(!problems.length && laterPart() && aloneSteps(drafted) && aloneSteps(drafted) <= project().most_alone / 2 ? [button('Approve, and plan the next part too', () => tell('build', { more: true }), 'plain')] : []),
      careful('Forget these steps', 'Really forget them?', () => tell('forget'))),
    askFor('Should all of it be different?', 'Ask for new steps', (text) => tell('steps', { text })),
  ];
}

/** How many steps the team could do while the player is away. None if there is only one, or if nobody could tell whether they work. */
const aloneSteps = (drafted = []) => {
  const all = [...project().tasks.filter((task) => task.state === 'waiting'), ...drafted], decide = project().tasks.some((task) => task.state === 'needs you');
  return all.length > 1 && all.length <= project().most_alone && !decide && all.every((step) => step.checks.length || step.screen) ? all.length : 0;
};
const night = (count) => el('p', `Going away, or to bed? The team can do all ${count} steps alone. Nothing changes in your project until you have looked at each one. Plug the laptop in, and leave it open. A step takes about 1 to 7 minutes.`);

const permission = () => [
  el('h4', project().page ? 'May the team open its pages on this computer?' : 'May the team run code on this computer?'),
  el('p', project().permission),
  el('p', `The Reviewer has to ${project().page ? 'use the page' : 'run the code'} to test it. You are asked once for each project.`),
  ...(aloneSteps() ? [night(aloneSteps())] : []),
  choices(button('Allow it for this project', () => tell('allow')), ...(aloneSteps() ? [button('Allow it, and work without me', () => tell('allow', { alone: true }), 'plain')] : [])),
];

const ready = (task) => [
  el('h4', `Next: ${task.title}`), el('p', by(task), { className: 'quiet' }), ...about(task),
  ...(aloneSteps() ? [night(aloneSteps())] : []),
  choices(button('Start', () => tell('work')), ...(aloneSteps() ? [button('Work without me', () => tell('work', { alone: true }), 'plain')] : []), careful('Skip this step', 'Really skip it?', () => tell('decide', { task: task.id, choice: 'skip' }))),
];

const working = () => [
  el('h4', '', { id: 'doing' }), el('p', '', { id: 'sofar', className: 'quiet' }),
  ...(project()?.shift ? [el('p', `The team works alone. ${project().tasks.filter((task) => task.state === 'needs you').length} steps are finished so far. You will look at each one before it counts.`)] : []),
  el('pre', '', { id: 'writing', className: 'dark' }),
  row(button('Stop', () => send('stop'), 'plain')),
  el('p', 'You can close the computer and walk around, or even close the page. The team keeps working as long as the terminal window is open.'),
];

/** Keep up with what is being written. */
function follow({ text, seconds, stopping }) {
  const [{ who, text: doing }] = project().history, box = $('writing');
  $('doing').textContent = `${who}: ${doing.replace(/^Started: /, '')}`;
  const reading = seconds < 60 ? 'Reading. The first time, the model also has to load' : 'Reading';
  $('sofar').textContent = stopping ? 'Stopping. This can take a moment.' : `${text ? `${words(text)} words` : reading}, ${clock(seconds)}`;
  const atEnd = box.scrollHeight - box.scrollTop - box.clientHeight < 40;
  // Steps and checks are written in a form that only the engine can read.
  box.textContent = text.startsWith('{') ? '' : text;
  box.hidden = !box.textContent;
  if (atEnd) box.scrollTop = box.scrollHeight;
}

function decide(task) {
  const who = NAMES[task.agent], stuck = task.state === 'stopped', { parts, after } = review(task, stuck);
  const pick = (choice) => () => tell('decide', { task: task.id, choice });
  const more = project().tasks.filter((other) => other.state === 'needs you' && other !== task).length, lost = task.needing.length;
  const sure = (text) => (lost ? `${text} ${lost} ${lost === 1 ? 'step needs' : 'steps need'} it and will go too` : text);
  return [
    ...(more ? [el('p', `The team finished ${more + 1} steps. Look at them one at a time. ${more === 1 ? 'One more comes' : `${more} more come`} after this one.`, { className: 'warning' })] : []),
    el('h4', stuck ? `The ${who} is stuck on: ${task.title}` : `The ${who} finished: ${task.title}`),
    ...parts, ...tryIt(), ...after,
    stuck
      ? choices(button('Let the agent try again', pick('again')), button('Split it into smaller steps', pick('smaller'), 'plain'), careful('Skip this step', sure('Really skip it?'), pick('skip')))
      : choices(button('Accept', pick('accept')), careful('Throw it away', sure('Really throw it away?'), pick('reject'))),
    askFor(stuck ? 'Or say what to do differently' : 'Or say what is wrong', 'Send it back', (text) => tell('problem', { task: task.id, text })),
  ];
}

/** A step can change what worked before. That can be on purpose, so the player decides which way is right. */
function question(task) {
  const who = NAMES[task.agent], { report } = task, pick = (choice) => () => tell('decide', { task: task.id, choice });
  const side = (title, text, other) => group('figure', '', el('figcaption', title), screen(text, other));
  const passed = report.checks.some((check) => !check.earlier) ? ', and it passes its own checks' : '';
  return [
    el('h4', 'Is the new way right?'),
    el('p', `The ${who} finished this step${passed}: ${task.title}`),
    el('p', `But something from an earlier step is different now. That can be what you want, or a mistake. If you keep the old way, the ${who} tries again.`),
    ...(report.again ? [el('p', `The ${who} already tried again, and it is still different.`, { className: 'warning' })] : []),
    ...report.sides.map(({ was, now }) => group('div', 'sides', side('Before', was, now), side('Now', now, was))),
    ...tryIt(), ...changed(report, who),
    choices(button('The new way is right', pick('replace')), button('Keep the old way', pick('again')), careful('Skip this step', 'Really skip it?', pick('skip'))),
    askFor('Or keep the old way, and say what to do instead', 'Send it back', (text) => tell('problem', { task: task.id, text })),
  ];
}

/** Without a check for it, nobody would notice if the agent only said that it fixed the problem. */
function proof(task) {
  const { why, checks } = task.draft, said = el('p', `You said: ${why}`, { className: 'goal' });
  const forget = button('Never mind', () => tell('forget'), 'plain'), screen = Boolean(task.screen);
  const own = project().page ? picker('Or pick a check yourself', { task: task.id }) : askFor(screen ? 'Or write it yourself. Put what the person types between < and >' : 'Or write it yourself, with one check on each line', 'Use my check', (text) => tell('prove', { task: task.id, text, screen }), 'plain', task.screen || (checks.length ? checks : task.checks).join('\n'));
  if (!checks.length) {
    return [
      el('h4', 'No check for this'), said, el('p', 'The Manager could not write a check that fails now, so nothing would prove the fix.', { className: 'warning' }),
      choices(button('Send it back anyway', () => tell('send', { task: task.id, proof: false })), forget),
      askFor('Or describe it another way. Say exactly what you typed and what should happen', 'Ask for a check again', (text) => tell('problem', { task: task.id, text })), own,
    ];
  }
  return [
    el('h4', 'Is this the right check?'), said, el('p', 'To prove the fix, this has to work too. It fails now.'), list(checks),
    choices(button('Add it and send the work back', () => tell('send', { task: task.id, proof: true })), button('Send it back without a check', () => tell('send', { task: task.id, proof: false }), 'plain'), forget),
    askFor('Is the check wrong? Say what should happen', 'Ask for a better check', (text) => tell('problem', { task: task.id, text })), own,
  ];
}

/** A page that no longer needs this app, and is no longer locked in by it. */
function asFile() {
  const box = row(button('Save as one file', async () => {
    const { file } = await tell('export');
    box.replaceChildren(el('p', 'Saved. Open it with a double-click. It works without this app and starts empty. It is no longer locked in then: like any page you open, it could use the internet.'), el('pre', file));
  }, 'plain'));
  return box;
}

/** Whether the plan has a part after the one whose steps are on the screen. */
const laterPart = () => project().part && project().part.number < project().part.of;

/** The next part of a big plan. It is planned only now, from what the page really is by now. */
const nextPart = ({ features, number, of }) => [
  el('p', `This part is finished. Try it before you go on, because the next part builds on it.`), ...tryIt(),
  el('h4', `Next: part ${number} of ${of}`), list(features),
  choices(button('Plan this part', () => tell('part')), careful('Leave this part out', 'Really leave it out?', () => tell('skip_part'))),
  askFor('Or add or fix something else first', 'Ask the Manager', (text) => tell('steps', { text })),
  ...(project().undo ? [row(careful(`Undo: ${project().undo}`, 'Really undo it?', () => tell('undo')))] : []),
];

const finished = () => [  el('p', project().page ? 'Your page is ready. You can open it here at any time. Its files are in this folder:' : 'Nothing is waiting. This is a normal folder with Git history, and it works without this app:'),
  el('pre', `${project().folder}${project().program && !project().page ? `\npython ${project().program}` : ''}`),
  ...tryIt(), ...(project().page ? [asFile()] : []),
  el('h4', 'What is next?'),
  askFor('What do you want to add or fix?', 'Ask the Manager', (text) => tell('steps', { text }), ''),
  ...(project().undo ? [row(careful(`Undo: ${project().undo}`, 'Really undo it?', () => tell('undo')))] : []),
];

/** An earlier step, only to look at. */
const earlier = (task) => [
  row(button('Back', () => choose(null), 'plain')),
  el('h4', `${task.title}: ${STATES[task.state].toLowerCase()}`), ...about(task),
  ...(task.report ? [...review(task).parts, ...review(task).after] : []),
];

function view() {
  const { busy, open } = state.team;
  if (busy) return working();
  if (fresh || !open) return idea();
  const looking = open.tasks.find((task) => task.id === chosen), task = openTask(open);
  if (looking) return earlier(looking);
  if (task?.draft) return proof(task);
  if (task?.state === 'stopped' && task.report.asks) return question(task);
  if (task && task.state !== 'waiting') return decide(task);
  if (task) return open.allowed ? ready(task) : permission();
  if (open.draft) return steps(open.draft);
  if (!open.plan) return first();
  if (!open.approved) return plan();
  if (begun(open) && open.part) return nextPart(open.part);
  return begun(open) ? finished() : planned();
}

/* ---------- drawing ---------- */

function choose(id) {
  chosen = id;
  drawBuild();
}

export function startFresh() {
  fresh = true;
  drawBuild();
}

function side() {
  const { projects, open, busy } = state.team, off = Boolean(busy);
  const pick = (name) => async () => {
    fresh = false;
    chosen = null;
    await send('open', { project: name });
    drawBuild();
  };
  const names = projects.toReversed().map(({ name, title }) => {
    const node = button(title, pick(name), 'plain');
    node.disabled = off;
    if (!fresh && name === open?.name) node.setAttribute('aria-current', 'true');
    return group('li', '', node);
  });
  const roadmap = fresh || !open ? [] : open.tasks.map((task) => {
    const node = button(task.title, () => choose(task.id === openTask(open)?.id ? null : task.id));
    node.disabled = off;
    return group('li', task.state.replace(' ', '-'), node, el('span', STATES[task.state]));
  });
  const start = button('New project', startFresh, 'plain');
  start.disabled = off || fresh || !open;
  $('build-side').replaceChildren(start, ...(names.length ? [el('h4', 'Projects'), group('ul', 'names', ...names)] : []), ...(roadmap.length ? [el('h4', 'Steps'), group('ul', 'steps', ...roadmap)] : []));
}

function history() {
  const box = el('details', '', { className: 'history' });
  const time = (moment) => new Date(moment).toLocaleString('en-US', { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' });
  box.append(el('summary', 'Everything that happened'), group('ul', '', ...project().history.map((event) => group('li', '', el('small', time(event.time)), el('span', `${event.who}: ${event.text}`)))));
  return box;
}

/** Projects with at least one tested change, next to the finished quests. */
function portfolio(projects) {
  $('made').replaceChildren(...projects.filter((made) => made.done).map(({ name, title, done, folder }) => group('section', '',
    el('h3', title), el('p', `Built with your AI team. You accepted ${done} ${done === 1 ? 'change' : 'changes'} that passed ${done === 1 ? 'its' : 'their'} checks.`),
    el('h4', 'Where it is'), el('pre', folder), row(button('Open it', async () => {
      await send('open', { project: name });
      fresh = false;
      select('build');
      drawBuild();
    })))));
  if ($('made').hasChildNodes()) $('no-portfolio').hidden = true;
}

/** Draw the screen again, but only if something on it changed. Otherwise half-typed answers would be lost. */
export function drawBuild(problem = "I can't reach the team's records.") {
  if (!state.team) {
    shown = '';
    $('build-side').replaceChildren();
    $('build-main').replaceChildren(el('p', problem, { className: 'trouble', role: 'alert' }));
    return;
  }
  const { busy, open, projects, trouble } = state.team;
  const key = JSON.stringify([fresh, chosen, Boolean(busy), open, projects, trouble]);
  if (key !== shown) {
    shown = key;
    const box = $('build-main'), focused = box.contains(document.activeElement), known = !fresh && open;
    side();
    portfolio(projects);
    box.replaceChildren(
      ...(known ? [el('h3', open.title, { tabIndex: -1 })] : []), ...(known && trouble ? [el('p', trouble, { className: 'trouble', role: 'alert' })] : []),
      ...view(), ...(known ? [history()] : []),
    );
    box.scrollTop = 0;
    if (focused) box.querySelector('h3')?.focus();
  }
  if (busy) follow(busy);
}
