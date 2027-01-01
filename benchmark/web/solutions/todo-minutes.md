FILE: index.html
```html
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width">
  <title>My tasks</title>
  <link rel="stylesheet" href="style.css">
</head>
<body>
  <h1>My tasks</h1>
  <form id="form">
    <label>Task <input id="title"></label>
    <label>Due <input id="due" type="date"></label>
    <label>Minutes <input id="minutes" type="number" min="1"></label>
    <button>Add</button>
  </form>
  <p id="message"></p>
  <p id="together"></p>
  <ul id="list"></ul>
  <script src="script.js"></script>
</body>
</html>
```

FILE: script.js
```javascript
function add(event) {
  event.preventDefault();
  const title = find('title').value.trim();
  const due = find('due').value;
  const minutes = Number(find('minutes').value);
  if (!title) return say('Write down the task first.');
  if (!due) return say('Choose a date.');
  if (!(minutes > 0)) return say('Write down how many minutes it takes.');
  say('');
  tasks.push({ title, due, minutes, done: false });
  find('title').value = '';
  find('minutes').value = '';
  save();
}

function makeRow(task) {
  const row = document.createElement('li');
  const text = document.createElement('span');
  text.textContent = `${task.due} ${task.title}${task.minutes ? `, ${task.minutes} minutes` : ''}`;
  const button = document.createElement('button');
  button.textContent = 'Delete';
  button.onclick = () => remove(task);
  row.append(makeTick(task), text, button);
  return row;
}

function show() {
  showList();
  find('together').textContent = `Together: ${tasks.reduce((sum, task) => sum + (task.minutes ?? 0), 0)}`;
}
```

I added the field, and a line with all minutes together.
