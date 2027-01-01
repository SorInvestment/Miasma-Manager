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
  <p id="late"></p>
  <ul id="list"></ul>
  <script src="script.js"></script>
</body>
</html>
```

FILE: script.js
```javascript
function showLate() {
  const today = new Date().toLocaleDateString('en-CA');
  find('late').textContent = `Late: ${tasks.filter((task) => !task.done && task.due < today).length}`;
}

function show() {
  showList();
  showLate();
}
```

Tasks that are done don't count.
