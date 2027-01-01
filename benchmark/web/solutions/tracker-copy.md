FILE: script.js
```javascript
function copy(entry) {
  entries.push({ ...entry });
  save();
}

function makeRow(entry) {
  const row = document.createElement('li');
  row.textContent = `${entry.date} ${entry.category} ${money(entry.amount)}`;
  const again = document.createElement('button');
  again.textContent = 'Copy';
  again.onclick = () => copy(entry);
  const button = document.createElement('button');
  button.textContent = 'Delete';
  button.onclick = () => remove(entry);
  row.append(again, button);
  return row;
}
```

I changed only what this needs.
