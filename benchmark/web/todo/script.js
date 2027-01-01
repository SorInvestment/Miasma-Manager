const find = (id) => document.getElementById(id);
const tasks = JSON.parse(localStorage.getItem('tasks') ?? '[]');

function save() {
  localStorage.setItem('tasks', JSON.stringify(tasks));
  show();
}

function say(text) {
  find('message').textContent = text;
}

function add(event) {
  event.preventDefault();
  const title = find('title').value.trim();
  const due = find('due').value;
  if (!title) return say('Write down the task first.');
  if (!due) return say('Choose a date.');
  say('');
  tasks.push({ title, due, done: false });
  find('title').value = '';
  save();
}

function remove(task) {
  tasks.splice(tasks.indexOf(task), 1);
  save();
}

function tick(task) {
  task.done = !task.done;
  save();
}

function makeTick(task) {
  const label = document.createElement('label');
  const box = document.createElement('input');
  box.type = 'checkbox';
  box.checked = task.done;
  box.onchange = () => tick(task);
  label.append(box, ' Done');
  return label;
}

function makeRow(task) {
  const row = document.createElement('li');
  const text = document.createElement('span');
  text.textContent = `${task.due} ${task.title}`;
  const button = document.createElement('button');
  button.textContent = 'Delete';
  button.onclick = () => remove(task);
  row.append(makeTick(task), text, button);
  return row;
}

function showList() {
  const earliestFirst = [...tasks].sort((a, b) => a.due.localeCompare(b.due));
  find('list').replaceChildren(...earliestFirst.map(makeRow));
}

function show() {
  showList();
}

find('due').value = new Date().toLocaleDateString('en-CA'); // This writes today like 2026-01-31.
find('form').onsubmit = add;
show();
