FILE: script.js
```javascript
function add(event) {
  event.preventDefault();
  const title = find('title').value.trim();
  const due = find('due').value;
  if (!title) return say('Write down the task first.');
  if (!due) return say('Choose a date.');
  if (due < new Date().toLocaleDateString('en-CA')) return say('This day is over. Choose today or a later day.');
  say('');
  tasks.push({ title, due, done: false });
  find('title').value = '';
  save();
}
```

Days before today are not accepted.
