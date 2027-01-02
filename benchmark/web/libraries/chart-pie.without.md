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
  <div id="pie"></div>
  <ul id="parts"></ul>
  <script src="script.js"></script>
</body>
</html>
```

FILE: style.css
```css
#pie { width: 200px; height: 200px; border-radius: 50%; }
```

FILE: script.js
```javascript
const COLORS = ['#3a5bd9', '#ffd166', '#06d6a0', '#ef476f'];

function showChart() {
  const some = [...new Set(entries.map((entry) => entry.category))];
  const numbers = some.map((name) => total(entries.filter((entry) => entry.category === name)));
  const names = some.map((name, n) => `${name} ${Math.round(numbers[n] / total(entries) * 100 * 10) / 10}%`);
  let from = 0;
  const slices = numbers.map((number, n) => {
    const to = from + (number / total(entries)) * 360;
    const slice = `${COLORS[n]} ${from}deg ${to}deg`;
    from = to;
    return slice;
  });
  find('pie').style.background = slices.length ? `conic-gradient(${slices.join(', ')})` : '';
  find('parts').replaceChildren(...names.map(makeLine));
}

function show() {
  showList();
  showTotals();
  showChart();
}
```

I added it.
