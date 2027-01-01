FILE: script.js
```javascript
function moveLater(task) {
  const day = new Date(`${task.due}T12:00`);
  day.setDate(day.getDate() + 1);
  task.due = day.toLocaleDateString('en-CA');
  save();
}

function makeRow(task) {
  const row = document.createElement('li');
  const text = document.createElement('span');
  text.textContent = `${task.due} ${task.title}`;
  const later = document.createElement('button');
  later.textContent = 'One day later';
  later.onclick = () => moveLater(task);
  const button = document.createElement('button');
  button.textContent = 'Delete';
  button.onclick = () => remove(task);
  row.append(makeTick(task), text, later, button);
  return row;
}
```

I changed only what this needs.
