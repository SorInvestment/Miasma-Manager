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
  <p id="left"></p>
  <ul id="list"></ul>
  <script src="script.js"></script>
</body>
</html>
```

FILE: script.js
```javascript
function show() {
  showList();
  const left = tasks.filter((task) => !task.done).length;
  find('left').textContent = `${left} ${left === 1 ? 'task' : 'tasks'} left`;
}
```

I added a line above the list with the number of tasks that are not done.
