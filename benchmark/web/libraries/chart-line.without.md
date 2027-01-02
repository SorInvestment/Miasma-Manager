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
  <h2>Chart</h2>
  <canvas id="chart" width="600" height="300"></canvas>
  <script src="script.js"></script>
</body>
</html>
```

FILE: script.js
```javascript
function showChart() {
  const names = [...new Set(entries.map((entry) => entry.date))].sort();
  let sum = 0;
  const numbers = names.map((name) => (sum += total(entries.filter((entry) => entry.date === name))));
  const pen = find('chart').getContext('2d');
  pen.clearRect(0, 0, 600, 300);
  pen.strokeStyle = '#3a5bd9';
  pen.beginPath();
  numbers.forEach((number, n) => {
    const x = 20 + (n * 560) / Math.max(1, numbers.length - 1);
    const y = 280 - (number / sum) * 250;
    if (n) pen.lineTo(x, y);
    else pen.moveTo(x, y);
  });
  pen.stroke();
  pen.fillStyle = '#2b2b33';
  names.forEach((name, n) => pen.fillText(name, (n * 560) / Math.max(1, numbers.length - 1), 295));
}

function show() {
  showList();
  showTotals();
  showChart();
}
```

I added it.
