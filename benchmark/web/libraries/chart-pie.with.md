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
  <div style="height: 300px"><canvas id="chart"></canvas></div>
  <script src="chart.js"></script>
  <script src="script.js"></script>
</body>
</html>
```

FILE: script.js
```javascript
let chart;

function showChart() {
  const some = [...new Set(entries.map((entry) => entry.category))];
  const numbers = some.map((name) => total(entries.filter((entry) => entry.category === name)));
  const names = some.map((name, n) => `${name} ${Math.round(numbers[n] / total(entries) * 100 * 10) / 10}%`);
  chart?.destroy();
  chart = new Chart(find('chart'), {
    type: 'pie',
    data: { labels: names, datasets: [{ label: 'Spent', data: numbers, backgroundColor: ['#3a5bd9', '#ffd166', '#06d6a0', '#ef476f'] }] },
    options: { animation: false, maintainAspectRatio: false },
  });
}

function show() {
  showList();
  showTotals();
  showChart();
}
```

I added it.
