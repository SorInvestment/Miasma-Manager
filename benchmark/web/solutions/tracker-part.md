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
  <p id="part"></p>
  <script src="script.js"></script>
</body>
</html>
```

FILE: script.js
```javascript
function showPart() {
  const rent = total(entries.filter((entry) => entry.category === 'Rent'));
  find('part').textContent = entries.length ? `Rent is ${Math.round((rent / total(entries)) * 100)}% of everything` : '';
}

function show() {
  showList();
  showTotals();
  showPart();
}
```

The line is empty while there are no expenses.
