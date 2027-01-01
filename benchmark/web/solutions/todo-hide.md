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
  <button id="hide" type="button">Hide done</button>
  <ul id="list"></ul>
  <script src="script.js"></script>
</body>
</html>
```

FILE: script.js
```javascript
let hidden = false;

function switchDone() {
  hidden = !hidden;
  find('hide').textContent = hidden ? 'Show done' : 'Hide done';
  show();
}

function showList() {
  const earliestFirst = tasks.filter((task) => !hidden || !task.done).sort((a, b) => a.due.localeCompare(b.due));
  find('list').replaceChildren(...earliestFirst.map(makeRow));
}

find('hide').onclick = switchDone;
```

I added the button and what it does.
