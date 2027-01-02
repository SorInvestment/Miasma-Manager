const find = (id) => document.getElementById(id);
const WIDTH = 600, HEIGHT = 400, SPEED = 4;
kontra.init(find('game'));
kontra.initKeys();
const player = kontra.Sprite({ name: 'player', x: 285, y: 350, width: 30, height: 30, color: '#ffd166' });

function say(text) {
  find('message').textContent = text;
}

/** The player stays on the field. */
function movePlayer() {
  if (kontra.keyPressed('arrowleft')) player.x -= SPEED;
  if (kontra.keyPressed('arrowright')) player.x += SPEED;
  if (kontra.keyPressed('arrowup')) player.y -= SPEED;
  if (kontra.keyPressed('arrowdown')) player.y += SPEED;
  player.x = Math.max(0, Math.min(WIDTH - player.width, player.x));
  player.y = Math.max(0, Math.min(HEIGHT - player.height, player.y));
}

/** One small step of the game, 60 times in a second. */
function update() {
  movePlayer();
}

/** Draw everything. The field is empty again each time. */
function render() {
  player.render();
}

addEventListener('keydown', (event) => {
  if (event.key.startsWith('Arrow') || event.key === ' ') event.preventDefault(); // Otherwise, the page scrolls.
});
const loop = kontra.GameLoop({ update, render });
loop.start();
