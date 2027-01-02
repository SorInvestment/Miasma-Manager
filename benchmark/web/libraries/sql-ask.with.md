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
  <h2>Ask</h2>
  <label>Question <input id="question"></label>
  <button id="ask">Ask</button>
  <ul id="answer"></ul>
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

function answer() {
  fillDatabase();
  const rows = db.exec(find('question').value)[0]?.values ?? [];
  find('answer').replaceChildren(...rows.map((row) => makeLine(row.join(', '))));
}

initSqlJs().then((SQL) => {
  db = new SQL.Database();
  db.run('CREATE TABLE expenses (date TEXT, category TEXT, amount REAL)');
  show();
});
find('ask').onclick = answer;
```

I added it.
