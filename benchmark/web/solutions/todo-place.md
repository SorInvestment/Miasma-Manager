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
    <label>Place <input id="place"></label>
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
  const place = find('place').value.trim();
  if (!title) return say('Write down the task first.');
  if (!due) return say('Choose a date.');
  say('');
  tasks.push({ title, due, place, done: false });
  find('title').value = '';
  find('place').value = '';
  save();
}

function makeRow(task) {
  const row = document.createElement('li');
  const text = document.createElement('span');
  text.textContent = `${task.due} ${task.title} ${task.place ?? ''}`;
  const button = document.createElement('button');
  button.textContent = 'Delete';
  button.onclick = () => remove(task);
  row.append(makeTick(task), text, button);
  return row;
}
```

I changed only what this needs.
