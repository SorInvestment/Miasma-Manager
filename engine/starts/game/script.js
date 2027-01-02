const find = (id) => document.getElementById(id);
const WIDTH = 600, HEIGHT = 400, PADDLE = 80, BALL = 12;
const pen = find('game').getContext('2d');
const keys = {}; // The keys that are held down right now, such as keys.w
const left = { x: 15, y: 160, score: 0 }, right = { x: 575, y: 160, score: 0 };
const ball = { x: 294, y: 194, right: 4, down: 2 }; // right and down say how far it moves each time.
let running = false;

function say(text) {
  find('message').textContent = text;
}

/* ---------- drawing ---------- */

/** Draw a part of the game. Every part needs a name, such as 'ball'. */
function box(name, x, y, width, height, color) {
  pen.part = name;
  pen.fillStyle = color;
  pen.fillRect(x, y, width, height);
}

function write(text, x, y) {
  pen.fillStyle = 'white';
  pen.font = '28px sans-serif';
  pen.textAlign = 'center';
  pen.fillText(text, x, y);
}

function draw() {
  box('background', 0, 0, WIDTH, HEIGHT, '#2a2845');
  box('left paddle', left.x, left.y, 10, PADDLE, '#ffd166');
  box('right paddle', right.x, right.y, 10, PADDLE, '#06d6a0');
  box('ball', ball.x, ball.y, BALL, BALL, 'white');
  write(`${left.score} : ${right.score}`, WIDTH / 2, 40);
}

/* ---------- moving ---------- */

/** Move a paddle up with -6 or down with 6. It stays on the field. */
function movePaddle(paddle, down) {
  paddle.y = Math.max(0, Math.min(HEIGHT - PADDLE, paddle.y + down));
}

function movePaddles() {
  if (keys.w) movePaddle(left, -6);
  if (keys.s) movePaddle(left, 6);
  if (keys.ArrowUp) movePaddle(right, -6);
  if (keys.ArrowDown) movePaddle(right, 6);
}

function touches(paddle) {
  return ball.x < paddle.x + 10 && ball.x + BALL > paddle.x && ball.y < paddle.y + PADDLE && ball.y + BALL > paddle.y;
}

function moveBall() {
  ball.x += ball.right;
  ball.y += ball.down;
  if (ball.y < 0 || ball.y > HEIGHT - BALL) ball.down = -ball.down;
  if (touches(left)) hit(1);
  if (touches(right)) hit(-1);
  if (ball.x < -BALL) point(right);
  if (ball.x > WIDTH) point(left);
}

/** The ball bounces off a paddle. way is 1 to the right and -1 to the left. */
function hit(way) {
  ball.right = Math.abs(ball.right) * way;
}

/** A player gets a point, and the ball starts in the middle again. */
function point(player) {
  player.score += 1;
  serve();
}

function serve() {
  Object.assign(ball, { x: 294, y: 194, right: -Math.sign(ball.right) * 4, down: 2 });
}

/* ---------- the game ---------- */

/** One small step of the game, 60 times in a second. */
function step() {
  if (!running) return;
  movePaddles();
  moveBall();
  draw();
}

function start() {
  running = true;
}

function stop() {
  running = false;
}

function restart() {
  Object.assign(left, { y: 160, score: 0 });
  Object.assign(right, { y: 160, score: 0 });
  Object.assign(ball, { x: 294, y: 194, right: 4, down: 2 });
  say('');
  draw();
}

addEventListener('keydown', (event) => {
  keys[event.key] = true;
  if (event.key.startsWith('Arrow')) event.preventDefault(); // Otherwise, the page scrolls.
});
addEventListener('keyup', (event) => {
  keys[event.key] = false;
});
find('start').onclick = start;
find('stop').onclick = stop;
find('restart').onclick = restart;
setInterval(step, 1000 / 60);
draw();
