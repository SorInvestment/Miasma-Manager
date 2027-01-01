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
  <div id="bars"></div>
  <h2>Payments</h2>
  <ul id="list"></ul>
  <script src="script.js"></script>
</body>
</html>
```
FILE: script.js
```javascript
function showBars() {
  const months = [...new Set(payments.map((payment) => payment.date.slice(0, 7)))].sort();
  const sums = months.map((month) => -total(payments.filter((payment) => payment.date.startsWith(month) && payment.cents < 0)));
  find('bars').replaceChildren(...months.map((month, i) => {
    const bar = document.createElement('div');
    Object.assign(bar.style, { width: `${(sums[i] / Math.max(...sums, 1)) * 100}%`, height: '20px', margin: '4px 0', background: 'teal' });
    bar.title = month;
    return bar;
  }));
}

function show() {
  showMonths();
  showPayments();
  showBars();
}
```
