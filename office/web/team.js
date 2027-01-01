// What the AI team is doing, and what its members say about it. Everything comes from the engine's records.
import { ask, state } from './quest.js';

export const NAMES = { builder: 'Builder', fixer: 'Fixer', upgrader: 'Upgrader', manager: 'Manager', reviewer: 'Reviewer' };
export const JOBS = {
  builder: 'I write new functions and small scripts.',
  fixer: 'I find and repair bugs.',
  upgrader: 'I add features to code that already works.',
};
/** What the player reads for each state of a task. */
export const STATES = {
  waiting: 'Waiting', working: 'Working', 'in review': 'In review', fixing: 'Fixing', 'needs you': 'Needs you', stopped: 'Needs you',
  start: 'Ready', done: 'Done', kept: 'Not tested', rejected: 'Thrown away', skipped: 'Skipped', undone: 'Undone',
};
const BUSY = ['working', 'fixing', 'in review'];

export const send = (action, body = {}) => ask(`/api/team/${action}`, body);
/** The step in progress, or the one the player has to look at next. The engine knows which one that is. */
export const openTask = (project) => project.tasks.find((task) => task.id === project.current);

/** Whether any work was ever asked for. A page that a project starts from doesn't count. */
export const begun = (project) => project.tasks.some((task) => task.state !== 'start');

/** Whether the player has to say if something from an earlier step should be different now. */
const asks = (task) => task?.state === 'stopped' && task.report.asks;

/** What is going on in the open project, and who has it now. Nothing if it is finished. */
export function now(team) {
  const project = team?.open;
  if (!project) return null;
  if (team.busy) {
    const [{ who, text }] = project.history;
    return { who: who.toLowerCase(), text: `${who}: ${text.replace(/^Started: |\.$/g, '')}`, busy: true };
  }
  const task = openTask(project), ask = (who, text) => ({ who, text, needs: true });
  if (task?.draft) return ask('manager', 'Read the new check');
  if (task?.state === 'needs you') return ask(task.agent, `Read the ${NAMES[task.agent]}'s change`);
  if (asks(task)) return ask(task.agent, 'Decide whether the new way is right');
  if (task?.state === 'stopped') return ask(task.agent, `The ${NAMES[task.agent]} is stuck and needs your help`);
  if (task) return ask(task.agent, project.allowed ? `Start the next step: ${task.title}` : 'Decide whether the team may run code');
  if (project.draft) return ask('manager', 'Read the steps');
  if (!project.plan) return ask('manager', 'Tell the Manager your idea');
  if (!project.approved) return ask('manager', 'Read the plan');
  if (project.part && begun(project)) return ask('manager', 'Plan the next part');
  return begun(project) ? null : ask('manager', 'Ask the Manager for the steps');
}

/** Up to four steps around the one that counts now, with a word for each. Nothing if the project is finished. */
export function roadmap(project) {
  const { tasks, approved, draft } = project, at = tasks.indexOf(openTask(project));
  if (at >= 0) return tasks.slice(Math.max(0, Math.min(at - 1, tasks.length - 4))).slice(0, 4).map((task) => [task.title, STATES[task.state]]);
  if (begun(project) && !draft) return null;
  return [['Make a plan', approved ? 'Done' : 'Next'], ['Split it into steps', approved ? 'Next' : 'Later'], ['Build each step', 'Later']];
}

/** Whether someone is really doing something at this moment. */
export const isBusy = (id) => Boolean(state.team?.busy) && BUSY.includes(state.team.open?.people[id]);

/** The words under a character's name. */
export function status(id, quest, team) {
  const word = team?.open?.people[id];
  if (id === 'secretary') return quest && !quest.started ? 'Has a quest' : 'Idle';
  if (id === 'reviewer') return state.reviewing || word === 'in review' ? 'Reviewing' : 'Idle';
  return id in NAMES ? STATES[word] ?? 'Idle' : 'No job yet';
}

export function verdict({ verdict: result, checks, still }) {
  const failed = checks.filter((check) => check.problem).length, all = checks.filter((check) => !check.outdated && !check.replaced).length + still;
  if (result === 'not tested') return 'Not tested. This step has no checks.';
  if (failed) return `${failed} of ${all} ${all === 1 ? 'check' : 'checks'} failed.`;
  if (result === 'failed') return 'It did not pass.';
  return ['The check passed.', 'Both checks passed.'][all - 1] ?? `All ${all} checks passed.`;
}

/* ---------- what they say: open(screen, what) opens the office computer ---------- */

/** What the Secretary reads from the records. */
export function news(team) {
  const project = team.open, going = now(team);
  if (!project) return "I don't have a record of any project yet. Tell the Manager what you want to build.";
  const say = !going ? 'has nothing waiting' : going.busy ? 'is being worked on' : 'is waiting for you';
  const [{ who, text }] = project.history;
  return `${project.title} ${say}. The last thing on record is from the ${who}: ${text}`;
}

export function managerSays(team, open) {
  const project = team.open, going = now(team);
  const show = ['Show me', () => open('build')], idea = ['I have a new idea', () => open('build', 'new')];
  if (!project) return { say: 'Tell me what you want to build. I write a plan, and nobody starts before you approve it.', choices: [['I have an idea', () => open('build', 'new')]] };
  if (team.busy) return { say: `We are working on ${project.title}. ${going.text}. The others wait, because we share one AI model.`, choices: [show] };
  if (going) return { say: `${project.title} is waiting for you. ${going.text}.`, choices: [show, idea] };
  const done = project.tasks.filter((task) => task.state === 'done').length;
  const tested = done ? ` ${done} ${done === 1 ? 'step is' : 'steps are'} done and tested.` : '';
  return { say: `${project.title} has nothing waiting.${tested} Do you want to add something?`, choices: [show, idea] };
}

export function agentSays(id, team, open) {
  const word = team.open?.people[id] ?? 'idle', task = team.open && openTask(team.open);
  const show = ['Show me', () => open('build')], record = ['What have you done?', () => open('team', id)];
  if (word === 'idle') return { say: `${JOBS[id]} I have nothing to do right now.`, choices: [record] };
  // Someone else can be busy with an earlier step.
  const mine = task.agent === id ? task : team.open.tasks.find((found) => found.agent === id && STATES[found.state] === STATES[word]);
  const say = {
    waiting: `I'm waiting for my turn. My next step is: ${mine.title}.`,
    working: `I'm working on this step: ${mine.title}.`,
    fixing: `A check failed, so I'm fixing this step: ${mine.title}.`,
    'in review': `The Reviewer is testing my work on this step: ${mine.title}.`,
    'needs you': asks(mine) ? `I finished this step: ${mine.title}. But something from an earlier step is different now. Is that right?`
      : mine.state === 'stopped' ? `I'm stuck on this step: ${mine.title}. See what failed, then tell me what to do.` : `I finished this step: ${mine.title}. Read my change, then decide.`,
  }[word];
  return { say, choices: [show, record] };
}

/** What the Reviewer says about the team's work, or nothing if there is none to talk about. */
export function reviewerSays(team, open) {
  const task = team?.open && openTask(team.open);
  if (task?.state === 'in review') return { say: `I'm testing the ${NAMES[task.agent]}'s work now.`, choices: [] };
  if (!['needs you', 'stopped'].includes(task?.state)) return null;
  const found = asks(task) ? 'Something from an earlier step is different now. Only you know whether that is right.' : `${verdict(task.report)} Read the change yourself before you accept it.`;
  return { say: `I tested the ${NAMES[task.agent]}'s work. ${found}`, choices: [['Show me', () => open('build')]] };
}
