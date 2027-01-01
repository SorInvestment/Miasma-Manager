FILE: script.js
```javascript
function finishAll() {
  for (const task of tasks) task.done = true;
  save();
}

const allDone = document.createElement('button');
allDone.textContent = 'All done';
allDone.onclick = finishAll;
find('list').before(allDone);
```

I added the button above the list.
