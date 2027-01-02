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
  <script src="script.js"></script>
</body>
</html>
```

FILE: script.js
```javascript
function showAbove() {
  const names = [...find('category').options].map((option) => option.text);
  const above = names.filter((name) => {
    const some = entries.filter((entry) => entry.category === name);
    return some.length && total(some) / some.length > 50;
  });
  find('above').textContent = `Above $50 on average: ${above.join(', ') || 'none'}`;
}

function show() {
  showList();
  showTotals();
  showAbove();
}
```

I added it.
