FILE: index.html
```html
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width">
  <title>My tasks</title>
  <link rel="stylesheet" href="style.css">
</head>
<body>
  <h1>My tasks</h1>
  <form id="form">
    <label>Task <input id="title"></label>
    <label>Due <input id="due" type="date"></label>
    <button>Add</button>
  </form>
  <p id="message"></p>
  <button id="sort" type="button">Sort by name</button>
  <ul id="list"></ul>
  <script src="script.js"></script>
</body>
</html>
```

FILE: script.js
```javascript
let byName = false;

function sortByName() {
  byName = true;
  show();
}

function showList() {
  const sorted = [...tasks].sort((a, b) => (byName ? a.title.localeCompare(b.title) : a.due.localeCompare(b.due)));
  find('list').replaceChildren(...sorted.map(makeRow));
}

find('sort').onclick = sortByName;
```

I changed only what this needs.
