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
  <h2>Most expensive days</h2>
  <ul id="days"></ul>
  <script src="script.js"></script>
</body>
</html>
```

FILE: script.js
```javascript
function showDays() {
  const days = [...new Set(entries.map((entry) => entry.date))].map((day) => [day, total(entries.filter((entry) => entry.date === day))]);
  const most = days.sort(([, a], [, b]) => b - a).slice(0, 3);
  find('days').replaceChildren(...most.map(([day, sum]) => makeLine(`${day}: ${money(sum)}`)));
}

function show() {
  showList();
  showTotals();
  showDays();
}
```

I added it.
