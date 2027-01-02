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
  <h2>Loan</h2>
  <label>Loan <input id="loan" type="number"></label>
  <label>Yearly rate in percent <input id="rate" type="number" step="any"></label>
  <label>Months <input id="loanMonths" type="number"></label>
  <button id="work">Work it out</button>
  <p id="each"></p>
  <h2>Payments</h2>
  <ul id="list"></ul>
  <script src="script.js"></script>
</body>
</html>
```
FILE: script.js
```javascript
function showLoan() {
  const each = monthlyPayment(Number(find('loan').value) * 100, Number(find('rate').value), Number(find('loanMonths').value));
  find('each').textContent = `Each month: ${dollars(each)}`;
}

find('work').onclick = showLoan;
```
