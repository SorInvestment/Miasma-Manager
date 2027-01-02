// A project that runs as a page: the player uses it here, locked in, and what they do on it can become a check.
import { note, show } from './page.js';
import { button, group, project, row, run, tell } from './build.js';
import { el } from './computer.js';
import { state } from './quest.js';

const LONGEST = 50; // after this many steps, opening the page again starts a new recording

/** A field with a label above it, for the forms below. */
const labeled = (text, field) => group('label', '', text, field);
const dropdown = (options) => group('select', '', ...options.map(([value, text]) => el('option', text, { value })));
const typed = () => el('input', '', { maxLength: 200, autocomplete: 'off' });

/** Send what a page saves one after the other, and only the latest if it changes faster. */
function keeper(name) {
  let latest = null, busy = false;
  return async (saved) => {
    latest = saved;
    if (busy) return;
    busy = true;
    while (latest) {
      const next = latest;
      latest = null;
      await tell('save_page', { project: name, saved: next }).catch((error) => { document.querySelector('.page-trouble')?.replaceChildren(`What you enter can't be saved: ${error.message}`); });
    }
    busy = false;
  };
}

/** The player's page. Everything they do on it is noted, so a mistake can be shown again without any AI. */
export function usePage() {
  const box = el('div', '', { className: 'page-box' }), place = el('div', '', { className: 'page' }), trouble = el('p', '', { className: 'page-trouble', role: 'alert' });
  let page, latest, doing, keep;

  const begin = (again) => {
    if (again && doing.steps.length < LONGEST) doing.steps.push({ do: 'reload' });
    else doing = { saved: latest, now: Date.now(), steps: [] };
    const frame = show(page, latest, ({ did, saved }) => {
      if (did) note(doing.steps, did);
      if (!saved) return;
      latest = saved;
      if (keep) keep(saved);
    });
    frame.title = project().title;
    place.replaceChildren(frame);
  };
  const open = async () => {
    const { opened } = await tell('open_page');
    page = opened.page;
    latest = opened.saved;
    keep = opened.keeps && keeper(project().name);
    begin(false);
    const about = opened.keeps ? 'This is your real page, and it keeps what you enter.' : 'This is your page with the change. Until you decide, nothing that you enter here is kept.';
    box.replaceChildren(el('p', about), place, trouble, row(button('Open it again', () => begin(true), 'plain')), wrong());
  };
  const wrong = () => {
    const shown = dropdown([['yes', 'Show this'], ['no', 'Not show this']]), words = Object.assign(typed(), { required: true });
    const about = "Show the mistake on the page first. What you did becomes a check, so a fix only counts if the mistake is really gone.";
    const form = group('form', 'ask', el('p', about), labeled('What should the page do?', shown), labeled('Which words or number?', words), el('button', "That's wrong", { className: 'plain' }));
    form.onsubmit = (event) => {
      event.preventDefault();
      run(() => tell('show_wrong', { ...doing, words: words.value, shown: shown.value === 'yes' }), form);
    };
    return form;
  };
  box.append(row(button('Open your page', open, 'plain')));
  return [el('h4', 'Try it yourself'), box];
}

/** What can be checked, and what each kind needs to know. The answers can only be what the form has. */
export function picker(title, target) {
  const names = (...types) => project().form.filter((field) => types.includes(field.type)).map(({ name }) => [name, name]);
  const { kinds: known, asks } = state.team.starts[project().start];
  const kinds = dropdown([['', 'Pick one'], ...Object.entries(known).filter(([kind]) => (kind !== 'total' || names('number').length) && (kind !== 'choice' || names('choice').length))]);
  const more = el('div', '', { className: 'pick' });
  kinds.onchange = () => {
    const asked = asks[kinds.value];
    if (asked) {
      const fields = Object.entries(asked).map(([name, [question, answer]]) => [name, question, Array.isArray(answer) ? dropdown(answer.map((one) => [one, one])) : typed()]);
      const about = () => Object.fromEntries(fields.map(([name, , field]) => [name, field.value]));
      return more.replaceChildren(...fields.map(([, question, field]) => labeled(question, field)), row(button('Use this check', () => tell('pick', { ...target, kind: kinds.value, about: about() }), 'plain')));
    }
    const values = () => [...more.querySelectorAll('select, input')].map((field) => field.value);
    const use = button('Use this check', () => tell('pick', { ...target, kind: kinds.value, about: ABOUT[kinds.value]?.(...values()) ?? {} }), 'plain');
    more.replaceChildren(...(PARTS[kinds.value]?.(names) ?? []), ...(kinds.value ? [row(use)] : []));
  };
  return group('div', 'ask', labeled(title, kinds), more);
}

const PARTS = {
  total: (names) => [labeled('Which number?', dropdown(names('number'))), labeled('Also separately for each of these?', dropdown([['', 'No, only for everything'], ...names('choice')]))],
  order: (names) => [
    labeled('Sorted by what?', dropdown(names('number', 'date', 'time', 'text'))),
    labeled('What stands at the top?', dropdown([['high', 'The highest, the newest, or Z'], ['low', 'The lowest, the oldest, or A']])),
  ],
  refuse: (names) => [labeled('Which field?', dropdown(names('number', 'date', 'time', 'text'))), labeled('A wrong value for it. Leave this empty if an empty field is wrong. If nothing can be added twice, type: the same again', typed())],
  field: () => [
    labeled('What is the new field called?', typed()), labeled('What goes in there?', dropdown([['text', 'Words'], ['number', 'A number'], ['date', 'A date'], ['choice', 'One of a few choices']])),
    labeled('Its choices, if it has any, such as: Cash, Card', typed()),
  ],
  choice: (names) => [labeled('Which field?', dropdown(names('choice'))), labeled('What is the new choice called?', typed())],
  words: () => [
    labeled('Which words?', typed()), labeled('The limit, if there is one', typed()),
    labeled('When does it show them?', dropdown([['', 'Pick one'], ['empty', 'Only when the list is empty'], ['entries', 'When there are three entries'], ['total', 'When the total is above the limit'], ['entry', 'When one entry is above the limit'], ['before', 'When the date of an entry is before today'], ['today', 'When the date of an entry is today'], ['after', 'When the date of an entry is after today']])),
  ],
  button: (names) => [
    labeled('What is on the button?', typed()), labeled('What does it do?', dropdown(Object.entries(state.team.does).map(([does, what]) => [does, `It ${what}`]))),
    labeled('To sort: by what?', dropdown(names('number', 'date', 'time', 'text'))), labeled('To sort: what stands at the top?', dropdown([['high', 'The highest, the newest, or Z'], ['low', 'The lowest, the oldest, or A']])),
    labeled('To show only some: by which field?', dropdown(names('choice'))), labeled('To show only some: which choice stays?', typed()),
  ],
  result: (names) => [
    labeled('Which words stand next to it on the page?', typed()), labeled('What does it work out?', dropdown(Object.entries(state.team.works))),
    labeled('Of which number?', dropdown(names('number'))), labeled('For the choice with the highest sum: a choice of what?', dropdown(names('choice'))),
    labeled('Which entries count?', dropdown(Object.entries(state.team.counts))),
    labeled('For only one choice: of which field?', dropdown(names('choice'))), labeled('For only one choice: which one?', typed()),
  ],
};
const ABOUT = {
  total: (field, each) => ({ field, ...(each && { each }) }),
  order: (field, first) => ({ field, first }),
  refuse: (field, wrong) => ({ field, wrong: wrong.trim() }),
  field: (name, type, choices) => ({ new: { name: name.trim(), type, ...(type === 'choice' && { choices: choices.split(',').map((one) => one.trim()).filter(Boolean) }) } }),
  choice: (field, choice) => ({ field, choice: choice.trim() }),
  button: (name, does, field, first, by, choice) => ({ button: name.trim(), does, ...(does === 'sort' && { field, first }), ...(does === 'only' && { field: by, choice: choice.trim() }) }),
  result: (label, works, field, each, counts, by, choice) => ({
    label: label.trim(), works, counts, ...(!['count', 'early', 'late', 'weekday'].includes(works) && { field }), ...(works === 'top' && { each }), ...(counts === 'choice' && { by, choice: choice.trim() }),
  }),
  words: (words, limit, when) => ({ words: words.trim(), when, ...(['total', 'entry'].includes(when) && { limit: limit.trim() }) }),
};
