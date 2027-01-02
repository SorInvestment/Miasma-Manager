FILE: script.js
```javascript
function double(entry) {
  entry.amount *= 2;
  save();
}

function makeRow(entry) {
  const row = document.createElement('li');
  row.textContent = `${entry.date} ${entry.category} ${money(entry.amount)}`;
  const twice = document.createElement('button');
  twice.textContent = 'Double';
  twice.onclick = () => double(entry);
  const button = document.createElement('button');
  button.textContent = 'Delete';
  button.onclick = () => remove(entry);
  row.append(twice, button);
  return row;
}
```

Each expense has the button now.
