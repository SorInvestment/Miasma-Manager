FILE: style.css
```css
.done { text-decoration: line-through; }
```

FILE: script.js
```javascript
function makeRow(task) {
  const row = document.createElement('li');
  const text = document.createElement('span');
  text.textContent = `${task.due} ${task.title}`;
  text.classList.toggle('done', task.done);
  const button = document.createElement('button');
  button.textContent = 'Delete';
  button.onclick = () => remove(task);
  row.append(makeTick(task), text, button);
  return row;
}
```

A done task gets a class, and the style crosses it out.
