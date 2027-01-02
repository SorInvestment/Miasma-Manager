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

function change(entry, cell) {
  const field = document.createElement('input');
  field.type = 'number';
  field.step = '0.01';
  field.value = entry.amount;
  field.onchange = () => {
    if (Number(field.value) > 0) entry.amount = Number(field.value);
    save();
  };
  cell.replaceChildren(field);
  field.focus();
}

function showTable() {
  const rows = entries.map((entry) => {
    const row = makeCells([entry.date, entry.category, money(entry.amount)]);
    row.lastChild.onclick = ({ target }) => target === row.lastChild && change(entry, row.lastChild);
    return row;
  });
  find('table').replaceChildren(makeCells(['Date', 'Category', 'Amount'], 'th'), ...rows);
}

function show() {
  showList();
  showTotals();
  showTable();
}
```

I added it.
