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
  <p id="average"></p>
  <h2>Payments</h2>
  <ul id="list"></ul>
  <script src="script.js"></script>
</body>
</html>
```
FILE: script.js
```javascript
function showAverage() {
  const months = new Set(payments.map((payment) => payment.date.slice(0, 7))).size;
  const went = -total(payments.filter((payment) => payment.cents < 0));
  find('average').textContent = months ? `Average month: ${dollars(Math.round(went / months))}` : '';
}

function show() {
  showMonths();
  showAverage();
  showPayments();
}
```
