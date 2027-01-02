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
  <div id="table"></div>
  <script src="tabulator.js"></script>
  <script src="script.js"></script>
</body>
</html>
```

FILE: script.js
```javascript
let table;

function showTable() {
  table?.destroy();
  table = new Tabulator('#table', {
    layout: 'fitColumns',
    data: entries.map((one) => ({ ...one, one })),
    columns: [
      { title: 'Date', field: 'date' },
      { title: 'Category', field: 'category' },
      { title: 'Amount', field: 'amount', sorter: 'number', formatter: (cell) => money(cell.getValue()), editor: 'number', cellEdited: (cell) => { cell.getData().one.amount = Number(cell.getValue()); setTimeout(save); } },
    ],
  });
}

function show() {
  showList();
  showTotals();
  showTable();
}
```

I added it.
