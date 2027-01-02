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
  <p id="last"></p>
  <ul id="list"></ul>
  <script src="script.js"></script>
</body>
</html>
```

FILE: script.js
```javascript
function showLast() {
  const last = [...tasks].sort((a, b) => a.due.localeCompare(b.due)).at(-1);
  find('last').textContent = last ? `Last: ${last.title}` : '';
}

function show() {
  showList();
  showLast();
}
```

The line is empty while there are no tasks.
