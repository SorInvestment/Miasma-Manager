FILE: script.js
```javascript
function makeRow(entry) {
  const row = document.createElement('li');
  const weekday = new Date(`${entry.date}T12:00`).toLocaleDateString('en-US', { weekday: 'long' });
  row.textContent = `${entry.date} ${weekday} ${entry.category} ${money(entry.amount)}`;
  const button = document.createElement('button');
  button.textContent = 'Delete';
  button.onclick = () => remove(entry);
  row.append(button);
  return row;
}
```

The day of the week stands after the date.
