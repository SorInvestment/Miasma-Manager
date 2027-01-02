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
  <h2>Table</h2>
  <table id="months"></table>
  <script src="sql.js"></script>
  <script src="script.js"></script>
</body>
</html>
```

FILE: script.js
```javascript
function makeCells(texts, kind = 'td') {
  const row = document.createElement('tr');
  row.append(...texts.map((text) => Object.assign(document.createElement(kind), { textContent: text })));
  return row;
}

let db;

function fillDatabase() {
  db.run('DELETE FROM expenses');
  for (const entry of entries) db.run('INSERT INTO expenses VALUES (?, ?, ?)', [entry.date, entry.category, entry.amount]);
}

function showMonths() {
  if (!db) return;
  fillDatabase();
  const rows = db.exec('SELECT substr(date, 1, 7), category, COUNT(*), SUM(amount) FROM expenses GROUP BY 1, category ORDER BY 1, 2')[0]?.values ?? [];
  const lines = rows.map(([month, category, count, sum]) => makeCells([month, category, count, money(sum)]));
  find('months').replaceChildren(makeCells(['Month', 'Category', 'Expenses', 'Sum'], 'th'), ...lines);
}

function show() {
  showList();
  showTotals();
  showMonths();
}

initSqlJs().then((SQL) => {
  db = new SQL.Database();
  db.run('CREATE TABLE expenses (date TEXT, category TEXT, amount REAL)');
  show();
});
```

I added it.
