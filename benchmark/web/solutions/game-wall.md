FILE: script.js
```javascript
const wall = { x: 150, y: 100, width: 10, height: 200 };

function hitWall() {
  const inside = ball.x < wall.x + wall.width && ball.x + BALL > wall.x && ball.y < wall.y + wall.height && ball.y + BALL > wall.y;
  if (inside) hit(ball.right > 0 ? -1 : 1);
}

function step() {
  if (!running) return;
  movePaddles();
  moveBall();
  hitWall();
  draw();
}

function draw() {
  box('background', 0, 0, WIDTH, HEIGHT, '#2a2845');
  box('wall', wall.x, wall.y, wall.width, wall.height, '#ef476f');
  box('left paddle', left.x, left.y, 10, PADDLE, '#ffd166');
  box('right paddle', right.x, right.y, 10, PADDLE, '#06d6a0');
  box('ball', ball.x, ball.y, BALL, BALL, 'white');
  write(`${left.score} : ${right.score}`, WIDTH / 2, 40);
}
```
