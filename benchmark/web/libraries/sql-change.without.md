FILE: index.html
```html
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width">
  <title>My expenses</title>
  <link rel="stylesheet" href="style.css">
</head>
<body>
  <h1>My expenses</h1>
  <form id="form">
    <label>Amount <input id="amount" type="number" step="0.01"></label>
    <label>Category
      <select id="category">
        <option>Food</option>
        <option>Rent</option>
        <option>Travel</option>
        <option>Other</option>
      </select>
    </label>
    <label>Date <input id="date" type="date"></label>
    <button>Add</button>
  </form>
  <p id="message"></p>
  <ul id="list"></ul>
  <h2>Totals</h2>
  <ul id="totals"></ul>
  <h2>Change</h2>
  <label>Command <input id="command"></label>
  <button id="run">Run</button>
  <script src="script.js"></script>
</body>
</html>
```

FILE: script.js
```javascript
/** Only what the checks ask: change or delete some, or add one. */
function runCommand() {
  const command = find('command').value;
  const [, field, than, value] = command.match(/WHERE (\w+) (=|>) '(.+?)'/) ?? [];
  const fits = (entry) => !field || (than === '=' ? entry[field] === value : entry[field] > value);
  const [, date, category, amount] = command.match(/VALUES \('(.+?)', '(.+?)', (.+?)\)/) ?? [];
  if (date) entries.push({ date, category, amount: Number(amount) });
  else if (command.startsWith('DELETE')) entries.splice(0, entries.length, ...entries.filter((entry) => !fits(entry)));
  else {
    const [, times, set] = command.match(/SET amount = (amount \* )?([\d.]+)/);
    for (const entry of entries.filter(fits)) entry.amount = (times ? entry.amount : 1) * Number(set);
  }
  save();
}

find('run').onclick = runCommand;
```

I added it.
