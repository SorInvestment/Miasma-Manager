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
  <table id="table"></table>
  <button id="prev">Prev</button>
  <button id="next">Next</button>
  <script src="script.js"></script>
</body>
</html>
```

FILE: script.js
```javascript
let first = 0;

function makeCells(texts, kind = 'td') {
  const row = document.createElement('tr');
  row.append(...texts.map((text) => Object.assign(document.createElement(kind), { textContent: text })));
  return row;
}

function showTable() {
  const sorted = [...entries].sort((a, b) => b.date.localeCompare(a.date));
  if (first >= sorted.length) first = 0;
  const rows = sorted.slice(first, first + 5).map((entry) => makeCells([entry.date, entry.category, money(entry.amount)]));
  find('table').replaceChildren(makeCells(['Date', 'Category', 'Amount'], 'th'), ...rows);
}

function show() {
  showList();
  showTotals();
  showTable();
}

function turn(by) {
  if (first + by >= 0 && first + by < entries.length) first += by;
  showTable();
}

find('prev').onclick = () => turn(-5);
find('next').onclick = () => turn(5);
```

I added it.
