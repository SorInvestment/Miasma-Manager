FILE: script.js
```javascript
function pause(event) {
  if (event.key !== ' ') return;
  event.preventDefault();
  running = !running;
}

addEventListener('keydown', pause);
```
