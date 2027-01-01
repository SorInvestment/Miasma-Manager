const find = (id) => document.getElementById(id);
const money = (number) => `$${number.toFixed(2)}`;
const entries = JSON.parse(localStorage.getItem('entries') ?? '[]');

function save() {
  localStorage.setItem('entries', JSON.stringify(entries));
  show();
}

function say(text) {
  find('message').textContent = text;
}

function add(event) {
  event.preventDefault();
  const amount = Number(find('amount').value);
  const category = find('category').value;
  const date = find('date').value;
  if (!(amount > 0)) return say('The amount has to be a number above zero.');
  if (!date) return say('Choose a date.');
  say('');
  entries.push({ amount, category, date });
  find('amount').value = '';
  save();
}

function remove(entry) {
  entries.splice(entries.indexOf(entry), 1);
  save();
}

function makeRow(entry) {
  const row = document.createElement('li');
  row.textContent = `${entry.date} ${entry.category} ${money(entry.amount)}`;
  const button = document.createElement('button');
  button.textContent = 'Delete';
  button.onclick = () => remove(entry);
  row.append(button);
  return row;
}

function showList() {
  const newestFirst = [...entries].sort((a, b) => b.date.localeCompare(a.date));
  find('list').replaceChildren(...newestFirst.map(makeRow));
}

function total(some) {
  return some.reduce((sum, entry) => sum + entry.amount, 0);
}

function makeLine(text) {
  const line = document.createElement('li');
  line.textContent = text;
  return line;
}

function showTotals() {
  const names = [...find('category').options].map((option) => option.text);
  const lines = names.map((name) => `${name}: ${money(total(entries.filter((entry) => entry.category === name)))}`);
  find('totals').replaceChildren(...[...lines, `Everything: ${money(total(entries))}`].map(makeLine));
}

function show() {
  showList();
  showTotals();
}

find('date').value = new Date().toLocaleDateString('en-CA'); // This writes today like 2026-01-31.
find('form').onsubmit = add;
show();
