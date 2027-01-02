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
  <p id="above">Above $50 on average: none</p>
  <script src="sql.js"></script>
  <script src="script.js"></script>
</body>
</html>
```

FILE: script.js
```javascript
let db;

function fillDatabase() {
  db.run('DELETE FROM expenses');
  for (const entry of entries) db.run('INSERT INTO expenses VALUES (?, ?, ?)', [entry.date, entry.category, entry.amount]);
}

function showAbove() {
  if (!db) return;
  fillDatabase();
  const rows = db.exec('SELECT category FROM expenses GROUP BY category HAVING AVG(amount) > 50')[0]?.values ?? [];
  find('above').textContent = `Above $50 on average: ${rows.map(([name]) => name).join(', ') || 'none'}`;
}

function show() {
  showList();
  showTotals();
  showAbove();
}

initSqlJs().then((SQL) => {
  db = new SQL.Database();
  db.run('CREATE TABLE expenses (date TEXT, category TEXT, amount REAL)');
  show();
});
```

I added it.
