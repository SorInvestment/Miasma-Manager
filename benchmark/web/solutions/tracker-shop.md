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
    <label>Shop <input id="shop"></label>
    <button>Add</button>
  </form>
  <p id="message"></p>
  <ul id="list"></ul>
  <h2>Totals</h2>
  <ul id="totals"></ul>
  <script src="script.js"></script>
</body>
</html>
```

FILE: script.js
```javascript
function add(event) {
  event.preventDefault();
  const amount = Number(find('amount').value);
  const category = find('category').value;
  const date = find('date').value;
  if (!(amount > 0)) return say('The amount has to be a number above zero.');
  const shop = find('shop').value.trim();
  if (!shop) return say('Write down the shop.');
  if (!date) return say('Choose a date.');
  say('');
  entries.push({ amount, category, date, shop });
  find('amount').value = '';
  find('shop').value = '';
  save();
}

function makeRow(entry) {
  const row = document.createElement('li');
  row.textContent = `${entry.date} ${entry.category} ${money(entry.amount)} ${entry.shop ?? ''}`;
  const button = document.createElement('button');
  button.textContent = 'Delete';
  button.onclick = () => remove(entry);
  row.append(button);
  return row;
}
```

I added the field, and the list shows it.
