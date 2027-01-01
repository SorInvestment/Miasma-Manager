FILE: script.js
```javascript
function putOff(task) {
  const day = new Date();
  day.setDate(day.getDate() + 1);
  task.due = day.toLocaleDateString('en-CA');
  save();
}

function makeRow(task) {
  const row = document.createElement('li');
  const text = document.createElement('span');
  text.textContent = `${task.due} ${task.title}`;
  const later = document.createElement('button');
  later.textContent = 'Tomorrow';
  later.onclick = () => putOff(task);
  const button = document.createElement('button');
  button.textContent = 'Delete';
  button.onclick = () => remove(task);
  row.append(makeTick(task), text, later, button);
  return row;
}
```

Each task can be put off now.
