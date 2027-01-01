FILE: script.js
```javascript
function movePaddles() {
  if (keys.w) movePaddle(left, -6);
  if (keys.s) movePaddle(left, 6);
  const gap = ball.y + BALL / 2 - (right.y + PADDLE / 2);
  movePaddle(right, Math.max(-4, Math.min(4, gap)));
}
```
