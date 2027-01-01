FILE: script.js
```javascript
function add(event) {
  event.preventDefault();
  const amount = Number(find('amount').value);
  const category = find('category').value;
  const date = find('date').value;
  if (!(amount > 0)) return say('The amount has to be a number above zero.');
  if (!date) return say('Choose a date.');
  say('Added.');
  entries.push({ amount, category, date });
  find('amount').value = '';
  save();
}
```

The message says Added after an expense was added.
