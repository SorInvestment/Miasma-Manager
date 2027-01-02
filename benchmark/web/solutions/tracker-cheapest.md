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
  <p id="cheapest"></p>
  <script src="script.js"></script>
</body>
</html>
```

FILE: script.js
```javascript
function showCheapest() {
  const amounts = entries.map((entry) => entry.amount);
  find('cheapest').textContent = entries.length ? `Cheapest: ${money(Math.min(...amounts))}` : '';
}

function show() {
  showList();
  showTotals();
  showCheapest();
}
```

The line is empty while there are no expenses.
