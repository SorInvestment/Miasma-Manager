FILE: script.js
```javascript
function isLate(task) {
  return !task.done && task.due < new Date().toLocaleDateString('en-CA');
}

function makeRow(task) {
  const row = document.createElement('li');
  const text = document.createElement('span');
  text.textContent = `${task.due} ${task.title}${isLate(task) ? ' Late' : ''}`;
  const button = document.createElement('button');
  button.textContent = 'Delete';
  button.onclick = () => remove(task);
  row.append(makeTick(task), text, button);
  return row;
}
```

I changed only what this needs.
