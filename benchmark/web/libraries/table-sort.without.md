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

let sortBy = 'date';

function showTable() {
  const sorted = [...entries].sort((a, b) => (sortBy === 'amount' ? a.amount - b.amount : a[sortBy].localeCompare(b[sortBy])));
  const top = makeCells(['Date', 'Category', 'Amount'], 'th');
  for (const title of top.children) {
    title.onclick = () => {
      sortBy = title.textContent.toLowerCase();
      showTable();
    };
  }
  find('table').replaceChildren(top, ...sorted.map((entry) => makeCells([entry.date, entry.category, money(entry.amount)])));
}

function show() {
  showList();
  showTotals();
  showTable();
}
```

I added it.
