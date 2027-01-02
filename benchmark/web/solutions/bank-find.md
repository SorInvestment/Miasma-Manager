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
  <label>Search <input id="search"></label>
  <ul id="list"></ul>
  <script src="script.js"></script>
</body>
</html>
```
FILE: script.js
```javascript
function showPayments() {
  const words = find('search').value.toLowerCase();
  const some = payments.filter((payment) => payment.text.toLowerCase().includes(words));
  const newestFirst = some.sort((a, b) => b.date.localeCompare(a.date));
  find('list').replaceChildren(...newestFirst.map((payment) => makeLine(payment.date, payment.text, dollars(payment.cents))));
}

find('search').oninput = showPayments;
```
