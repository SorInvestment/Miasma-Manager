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
    <label>Priority
      <select id="priority">
        <option>High</option>
        <option>Normal</option>
        <option>Low</option>
      </select>
    </label>
    <button>Add</button>
  </form>
  <p id="message"></p>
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
  const priority = find('priority').value;
  if (!title) return say('Write down the task first.');
  if (!due) return say('Choose a date.');
  say('');
  tasks.push({ title, due, priority, done: false });
  find('title').value = '';
  save();
}

function makeRow(task) {
  const row = document.createElement('li');
  const text = document.createElement('span');
  text.textContent = `${task.due} ${task.title} ${task.priority ?? ''}`;
  const button = document.createElement('button');
  button.textContent = 'Delete';
  button.onclick = () => remove(task);
  row.append(makeTick(task), text, button);
  return row;
}
```

I added the field, and the list shows it.
