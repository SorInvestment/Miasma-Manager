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
  <p id="treats"></p>
  <h2>Payments</h2>
  <ul id="list"></ul>
  <script src="script.js"></script>
</body>
</html>
```
FILE: script.js
```javascript
function showTreats() {
  const treats = payments.filter((payment) => /coffee/i.test(payment.text) && payment.cents < 0);
  find('treats').textContent = treats.length ? `Treats ${dollars(-total(treats))}` : '';
}

function show() {
  showMonths();
  showTreats();
  showPayments();
}
```
