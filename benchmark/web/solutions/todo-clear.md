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
  <ul id="list"></ul>
  <button id="clear" type="button">Clear done</button>
  <script src="script.js"></script>
</body>
</html>
```

FILE: script.js
```javascript
function clearDone() {
  const open = tasks.filter((task) => !task.done);
  tasks.splice(0, tasks.length, ...open);
  save();
}

find('clear').onclick = clearDone;
```

I added the button and what it does.
