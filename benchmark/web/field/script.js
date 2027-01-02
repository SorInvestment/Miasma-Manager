const find = (id) => document.getElementById(id);
const WIDTH = 600, HEIGHT = 400, SPEED = 4;
const pen = find('game').getContext('2d');
const keys = {}; // The keys that are held down right now, such as keys.ArrowLeft
const player = { x: 285, y: 350, width: 30, height: 30 };
let running = true;

function say(text) {
  find('message').textContent = text;
}

/** Draw a part of the game. Every part needs a name, such as 'player'. */
function box(name, x, y, width, height, color) {
  pen.part = name;
  pen.fillStyle = color;
  pen.fillRect(x, y, width, height);
}

function draw() {
  box('background', 0, 0, WIDTH, HEIGHT, '#2a2845');
  box('player', player.x, player.y, player.width, player.height, '#ffd166');
}

/** The player stays on the field. */
function movePlayer() {
  if (keys.ArrowLeft) player.x -= SPEED;
  if (keys.ArrowRight) player.x += SPEED;
  if (keys.ArrowUp) player.y -= SPEED;
  if (keys.ArrowDown) player.y += SPEED;
  player.x = Math.max(0, Math.min(WIDTH - player.width, player.x));
  player.y = Math.max(0, Math.min(HEIGHT - player.height, player.y));
}

/** One small step of the game, 60 times in a second. */
function step() {
  if (!running) return;
  movePlayer();
  draw();
}

addEventListener('keydown', (event) => {
  keys[event.key] = true;
  if (event.key.startsWith('Arrow') || event.key === ' ') event.preventDefault(); // Otherwise, the page scrolls.
});
addEventListener('keyup', (event) => {
  keys[event.key] = false;
});
setInterval(step, 1000 / 60);
draw();
