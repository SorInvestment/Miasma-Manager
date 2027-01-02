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
  <ul id="bars"></ul>
  <script src="script.js"></script>
</body>
</html>
```

FILE: style.css
```css
.bar { display: inline-block; height: 16px; background: #3a5bd9; }
```

FILE: script.js
```javascript
function makeBar(name, number, most) {
  const line = document.createElement('li');
  const bar = document.createElement('span');
  bar.className = 'bar';
  bar.style.width = `${(number / most) * 300}px`;
  line.append(bar, ` ${name}`);
  return line;
}

function showChart() {
  const chosen = find('month').value;
  const months = [...new Set(entries.map((entry) => entry.date.slice(0, 7)))].sort().reverse();
  find('month').replaceChildren(...months.map((month) => new Option(month)));
  if (months.includes(chosen)) find('month').value = chosen;
  const some = entries.filter((entry) => entry.date.startsWith(find('month').value));
  const names = [...new Set(some.map((entry) => entry.category))];
  const numbers = names.map((name) => total(some.filter((entry) => entry.category === name)));
  const most = Math.max(...numbers);
  find('bars').replaceChildren(...names.map((name, n) => makeBar(name, numbers[n], most)));
}

function show() {
  showList();
  showTotals();
  showChart();
}

find('month').onchange = showChart;
```

I added it.
