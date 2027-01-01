FILE: script.js
```javascript
let steps = 0;

function step() {
  if (!running) return;
  movePaddles();
  moveBall();
  draw();
  steps += 1;
  if (steps < 30 * 60) return;
  stop();
  say('Time is up');
}

function restart() {
  steps = 0;
  Object.assign(left, { y: 160, score: 0 });
  Object.assign(right, { y: 160, score: 0 });
  Object.assign(ball, { x: 294, y: 194, right: 4, down: 2 });
  say('');
  draw();
}
```
