// Quest progress from the server, and what the Secretary and Reviewer say about it.
// Everything they say comes from saved records and real test runs.

export const state = { xp: 0, quests: [], reviewing: false, changed: () => {} };
/** The quest to guide the player through: one in progress, then one not finished and seen, then the last one. */
export const pick = (quests) => quests.find((quest) => quest.started && !quest.finished) ?? quests.find((quest) => !quest.finished || !quest.shown) ?? quests.at(-1);
export const current = () => pick(state.quests);
export const thing = (quest) => quest.title.toLowerCase();

export async function ask(path, body = {}) {
  let response;
  try {
    response = await fetch(path, { method: 'POST', headers: { 'X-Token': location.hash.slice(1) }, body: JSON.stringify(body) });
  } catch {
    throw new Error('The office stopped answering. Check the terminal window it was started from.');
  }
  const answer = await response.json();
  if (!response.ok) throw new Error(answer.error);
  if (answer.progress) {
    Object.assign(state, answer.progress);
    state.changed();
  }
  return answer;
}
export const act = (action, body, id = current().id) => ask(`/api/quest/${action}`, { quest: id, ...body });

export async function review(code, id) {
  state.reviewing = true;
  state.changed();
  try {
    return (await act('review', { code }, id)).review;
  } finally {
    state.reviewing = false;
    state.changed();
  }
}

/** The one thing to do next, and where in the office to do it. */
export function objective(quest) {
  if (!quest.started) return { text: 'Talk to the Secretary', at: 'secretary' };
  if (quest.finished) return quest.shown ? { text: 'All done. The next quest is not built yet' } : { text: `See your ${thing(quest)} on the shelf in your office`, at: 'shelf' };
  if (!quest.played) return { text: quest.next.try, at: 'desk' };
  if (quest.review?.approved === false) return { text: 'The Reviewer sent it back. Try another fix', at: 'desk' };
  return { text: quest.next.fix, at: 'desk' };
}

export function verdict({ approved, earned, error, checks }) {
  if (error) return 'Your code stopped with an error, so I could not check it.';
  const passed = checks.filter((check) => !check.problem).length;
  if (approved) return `Approved. All ${passed} checks passed.${earned ? ` You earned ${earned} XP.` : ''}`;
  return `Not yet. ${passed} of ${checks.length} checks passed.`;
}

export const PERMISSION = 'This runs the code on your computer with your own permissions. It is not in a sandbox. It is stopped after 10 seconds.';

const day = (date) => new Date(`${date}T12:00`).toLocaleDateString('en-US', { month: 'long', day: 'numeric', year: 'numeric' });

const TEAM = ['Who works here?', 'The Reviewer tests your work and I keep the records. Both of us are ready. The Manager and the agents still need to be connected to AI.'];

/** What a character says, plus replies to choose from. A reply is text, or a function that may return the next lines. */
function offer(quest, open) {
  return {
    say: quest.offer,
    choices: [
      ['Take the quest', async () => {
        await act('start', {}, quest.id);
        return { say: 'It is on the computer in your office, past the glass on the right. Follow the marker.', choices: [['Open it from here', () => open('project')]] };
      }],
      ['What do I have to do?', `${quest.task} The Reviewer tests your work. If it passes, you earn ${quest.xp} XP.`],
    ],
  };
}

export function secretary(quests, xp, open) {
  const quest = pick(quests), finished = quests.filter((found) => found.finished);
  const list = finished.map((found) => `the ${thing(found)} on ${day(found.finished)}`).join(' and ');
  const record = ({ reviews }) => (reviews ? `You have sent it to the Reviewer ${reviews === 1 ? 'once' : `${reviews} times`}.` : "I don't have a record of any reviews yet.");
  const history = ['What have I finished?', `You finished ${list}. You have ${xp} XP.`];
  if (!quest.started) {
    const { say, choices } = offer(quest, open);
    return { say, choices: [...choices, ...(finished.length ? [history] : []), TEAM] };
  }
  if (!quest.finished) {
    const last = quest.review ? ` The last result: ${verdict(quest.review)}` : '';
    return {
      say: `You are working on the ${thing(quest)}. Next: ${objective(quest).text}.`,
      choices: [['Open my computer', () => open('project')], ['How is it going?', record(quest) + last], ...(finished.length ? [history] : []), TEAM],
    };
  }
  const coming = quests.find((found) => !found.started);
  return {
    say: `You finished ${list}. You have ${xp} XP. ${coming ? 'I have another job when you are ready.' : 'The next quest is not built yet.'}`,
    choices: [...(coming ? [['What is the job?', () => offer(coming, open)]] : []), ['Show me what I built', () => open('portfolio')], ['How did it go?', record(quest)], TEAM],
  };
}

export function reviewer(quest, open) {
  const details = ['Show me every check', () => open('checks')];
  const check = async () => {
    const result = await review();
    const problem = result.checks.find((item) => item.problem);
    return {
      say: verdict(result) + (problem ? ` The first problem: ${problem.problem}` : '') + (result.earned ? ' It is on the shelf in your office.' : ''),
      choices: [details],
    };
  };
  if (!quest.started) return { say: 'Nothing to review right now. The Secretary has a quest for you.', choices: [] };
  if (quest.predict && !quest.prediction) return { say: 'Make your prediction first. Then I can check your work.', choices: [['Open my computer', () => open('project')]] };
  const allow = () => ({ say: `I need to run your code to check it. ${PERMISSION}`, choices: [['Allow and check', async () => (await act('allow'), check())]] });
  return {
    say: quest.review ? `Here is my last review. ${verdict(quest.review)}` : 'I run your code and test it. I go by what it does, not by what anyone says it does.',
    choices: [['Check my work', quest.allowed ? check : allow], ...(quest.review ? [details] : [])],
  };
}

export function status(id, quest) {
  if (id === 'secretary') return quest && !quest.started ? 'Has a quest' : 'Idle';
  if (id === 'reviewer') return state.reviewing ? 'In review' : 'Idle';
  return 'Not connected';
}
