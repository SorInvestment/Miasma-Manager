// Quest progress from the server, and what the Secretary and Reviewer say about it.
// Everything they say comes from saved records and real test runs.

export const state = { xp: 0, quests: [], reviewing: false, changed: () => {} };
export const current = () => state.quests[0];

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
export const act = (action, body) => ask(`/api/quest/${action}`, { quest: current().id, ...body });

export async function review(code) {
  state.reviewing = true;
  state.changed();
  try {
    return (await act('review', { code })).review;
  } finally {
    state.reviewing = false;
    state.changed();
  }
}

/** The one thing to do next, and where in the office to do it. */
export function objective(quest) {
  if (!quest.started) return { text: 'Talk to the Secretary', at: 'secretary' };
  if (quest.finished) return quest.shown ? { text: 'All done. The next quest is not built yet' } : { text: 'See your quiz game on the shelf in your office', at: 'shelf' };
  if (!quest.played) return { text: 'Play the quiz game on your computer', at: 'desk' };
  if (quest.review?.approved === false) return { text: 'The Reviewer sent it back. Try another fix', at: 'desk' };
  return { text: 'Find the bug on your computer, then fix it', at: 'desk' };
}

export function verdict({ approved, earned, error, checks }) {
  if (error) return 'Your code stopped with an error, so I could not check it.';
  const passed = checks.filter((check) => !check.problem).length;
  if (approved) return `Approved. All ${passed} checks passed.${earned ? ` You earned ${earned} XP.` : ''}`;
  return `Not yet. ${passed} of ${checks.length} checks passed.`;
}

export const PERMISSION = 'This runs the code on your computer with your own permissions. It is not in a sandbox. It is stopped after 10 seconds.';

const day = (date) => new Date(`${date}T12:00`).toLocaleDateString('en-US', { month: 'long', day: 'numeric', year: 'numeric' });

/** What a character says, plus replies to choose from. A reply is text, or a function that may return the next lines. */
export function secretary(quest, xp, open) {
  const team = ['Who works here?', 'The Reviewer tests your work and I keep the records. Both of us are ready. The Manager and the agents still need to be connected to AI.'];
  if (!quest.started) {
    return {
      say: quest.offer,
      choices: [
        ['Take the quest', async () => {
          await act('start');
          return { say: 'It is on the computer in your office, past the glass on the right. Follow the marker.', choices: [['Open it from here', () => open('project')]] };
        }],
        ['What do I have to do?', `Play the game, find the bug in its code, and fix it. The Reviewer tests your fix. If it passes, you earn ${quest.xp} XP.`],
        team,
      ],
    };
  }
  const count = quest.reviews === 1 ? 'once' : `${quest.reviews} times`;
  const record = quest.reviews ? `You have sent it to the Reviewer ${count}.` : "I don't have a record of any reviews yet.";
  if (!quest.finished) {
    return {
      say: `You are working on the ${quest.title.toLowerCase()}. Next: ${objective(quest).text}.`,
      choices: [['Open my computer', () => open('project')], ['How is it going?', quest.review ? `${record} The last result: ${verdict(quest.review)}` : record], team],
    };
  }
  return {
    say: `You finished the ${quest.title.toLowerCase()} on ${day(quest.finished)}. You have ${xp} XP. The next quest is not built yet.`,
    choices: [['Show me what I built', () => open('portfolio')], ['How did it go?', record], team],
  };
}

export function reviewer(quest, open) {
  const details = ['Show me every check', () => open('project')];
  const check = async () => {
    const result = await review();
    const problem = result.checks.find((item) => item.problem);
    return {
      say: verdict(result) + (problem ? ` The first problem: ${problem.problem}` : '') + (result.earned ? ' It is on the shelf in your office.' : ''),
      choices: [details],
    };
  };
  if (!quest.started) return { say: 'Nothing to review yet. The Secretary has a quest for you.', choices: [] };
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
