FILE: script.js
```javascript
function add(event) {
  event.preventDefault();
  const amount = Number(find('amount').value);
  const category = find('category').value;
  const date = find('date').value;
  if (!(amount > 0)) return say('The amount has to be a number above zero.');
  if (amount > 1000) return say('The amount can be 1000 at most.');
  if (!date) return say('Choose a date.');
  say('');
  entries.push({ amount, category, date });
  find('amount').value = '';
  save();
}
```

An amount above 1000 is refused now.
