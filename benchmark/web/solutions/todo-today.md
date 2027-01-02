FILE: script.js
```javascript
function makeRow(task) {
  const row = document.createElement('li');
  const text = document.createElement('span');
  const today = new Date().toLocaleDateString('en-CA');
  text.textContent = `${task.due} ${task.title}${task.due === today && !task.done ? ' Today' : ''}`;
  const button = document.createElement('button');
  button.textContent = 'Delete';
  button.onclick = () => remove(task);
  row.append(makeTick(task), text, button);
  return row;
}
```

A task that is due today says so.
