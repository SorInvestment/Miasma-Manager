FILE: index.html
```html
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width">
  <title>My bank file</title>
  <link rel="stylesheet" href="style.css">
</head>
<body>
  <h1>My bank file</h1>
  <label>Bank file (CSV) <input id="file" type="file" accept=".csv"></label>
  <p>The file stays on this computer.</p>
  <p id="message"></p>
  <h2>Months</h2>
  <ul id="months"></ul>
  <h2>Payments</h2>
  <button id="biggest">Biggest first</button>
  <ul id="list"></ul>
  <script src="script.js"></script>
</body>
</html>
```
FILE: script.js
```javascript
let biggestFirst = false;

function showPayments() {
  const sorted = [...payments].sort((a, b) => (biggestFirst ? a.cents - b.cents : b.date.localeCompare(a.date)));
  find('list').replaceChildren(...sorted.map((payment) => makeLine(payment.date, payment.text, dollars(payment.cents))));
}

function sortByCost() {
  biggestFirst = true;
  showPayments();
}

find('biggest').onclick = sortByCost;
```
