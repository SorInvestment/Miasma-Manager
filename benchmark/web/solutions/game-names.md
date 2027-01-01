FILE: script.js
```javascript
function draw() {
  box('background', 0, 0, WIDTH, HEIGHT, '#2a2845');
  box('left paddle', left.x, left.y, 10, PADDLE, '#ffd166');
  box('right paddle', right.x, right.y, 10, PADDLE, '#06d6a0');
  box('ball', ball.x, ball.y, BALL, BALL, 'white');
  write(`Ana ${left.score} : ${right.score} Ben`, WIDTH / 2, 40);
}
```
