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
  <label>Month <select id="month"></select></label>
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
  const chosen = find('month').value;
  const months = [...new Set(entries.map((entry) => entry.date.slice(0, 7)))].sort().reverse();
  find('month').replaceChildren(...months.map((month) => new Option(month)));
  if (months.includes(chosen)) find('month').value = chosen;
  const some = entries.filter((entry) => entry.date.startsWith(find('month').value));
  const names = [...new Set(some.map((entry) => entry.category))];
  const numbers = names.map((name) => total(some.filter((entry) => entry.category === name)));
  chart?.destroy();
  chart = new Chart(find('chart'), {
    type: 'bar',
    data: { labels: names, datasets: [{ label: 'Spent', data: numbers, backgroundColor: '#3a5bd9' }] },
    options: { animation: false, maintainAspectRatio: false, scales: { y: { beginAtZero: true } } },
  });
}

function show() {
  showList();
  showTotals();
  showChart();
}

find('month').onchange = showChart;
```

I added it.
