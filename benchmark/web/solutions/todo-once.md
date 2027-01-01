FILE: script.js
```javascript
function add(event) {
  event.preventDefault();
  const title = find('title').value.trim();
  const due = find('due').value;
  if (!title) return say('Write down the task first.');
  if (!due) return say('Choose a date.');
  if (tasks.some((task) => task.title.toLowerCase() === title.toLowerCase())) return say('This task is already in the list.');
  say('');
  tasks.push({ title, due, done: false });
  find('title').value = '';
  save();
}
```

The page looks for the name before it adds a task.
