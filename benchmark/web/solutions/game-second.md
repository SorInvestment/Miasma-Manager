FILE: script.js
```javascript
const ball2 = { x: 294, y: 100, right: -4, down: 2 };

function draw() {
  box('background', 0, 0, WIDTH, HEIGHT, '#2a2845');
  box('left paddle', left.x, left.y, 10, PADDLE, '#ffd166');
  box('right paddle', right.x, right.y, 10, PADDLE, '#06d6a0');
  box('ball', ball.x, ball.y, BALL, BALL, 'white');
  box('ball 2', ball2.x, ball2.y, BALL, BALL, 'white');
  write(`${left.score} : ${right.score}`, WIDTH / 2, 40);
}

function moveSecond() {
  ball2.x += ball2.right;
  ball2.y += ball2.down;
  if (ball2.y < 0 || ball2.y > HEIGHT - BALL) ball2.down = -ball2.down;
  const meets = (paddle) => ball2.x < paddle.x + 10 && ball2.x + BALL > paddle.x && ball2.y < paddle.y + PADDLE && ball2.y + BALL > paddle.y;
  if (meets(left)) ball2.right = 4;
  if (meets(right)) ball2.right = -4;
  if (ball2.x > -BALL && ball2.x < WIDTH) return;
  (ball2.x < 0 ? right : left).score += 1;
  Object.assign(ball2, { x: 294, y: 100 });
}

function step() {
  if (!running) return;
  movePaddles();
  moveBall();
  moveSecond();
  draw();
}
```
