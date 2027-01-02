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
  <button id="again" type="button">Start again</button>
  <ul id="list"></ul>
  <script src="script.js"></script>
</body>
</html>
```

FILE: script.js
```javascript
function startAgain() {
  for (const task of tasks) task.done = false;
  save();
}

find('again').onclick = startAgain;
```

I added the button and what it does.
