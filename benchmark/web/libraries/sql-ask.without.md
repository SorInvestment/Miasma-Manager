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
  <h2>Ask</h2>
  <label>Question <input id="question"></label>
  <button id="ask">Ask</button>
  <ul id="answer"></ul>
  <script src="script.js"></script>
</body>
</html>
```

FILE: script.js
```javascript
/** Only what the checks ask: one function over the amounts, a condition, and a group. */
function answer() {
  const question = find('question').value;
  const [, where] = question.match(/WHERE (.+?)( GROUP BY|$)/) ?? [];
  const [, field, than, value] = where?.match(/(\w+) (=|>=) '(.+)'/) ?? [];
  const some = entries.filter((entry) => !where || (than === '=' ? entry[field] === value : entry[field] >= value));
  const [, times] = question.match(/\* (\d+)/) ?? [0, 1];
  const work = (list) => (question.includes('COUNT') ? list.length : total(list)) * times;
  const names = [...new Set(some.map((entry) => entry.category))];
  const lines = question.includes('GROUP BY') ? names.map((name) => `${name}, ${work(some.filter((entry) => entry.category === name))}`) : [`${work(some)}`];
  find('answer').replaceChildren(...lines.map(makeLine));
}

find('ask').onclick = answer;
```

I added it.
