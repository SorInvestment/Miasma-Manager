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

function showMonths() {
  const keys = [...new Set(entries.map((entry) => `${entry.date.slice(0, 7)} ${entry.category}`))].sort();
  const lines = keys.map((key) => {
    const [month, category] = key.split(' ');
    const some = entries.filter((entry) => entry.date.startsWith(month) && entry.category === category);
    return makeCells([month, category, some.length, money(total(some))]);
  });
  find('months').replaceChildren(makeCells(['Month', 'Category', 'Expenses', 'Sum'], 'th'), ...lines);
}

function show() {
  showList();
  showTotals();
  showMonths();
}
```

I added it.
