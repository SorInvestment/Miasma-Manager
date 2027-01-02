FILE: index.html
```html
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width">
  <title>My game</title>
  <link rel="stylesheet" href="style.css">
</head>
<body>
  <h1>My game</h1>
  <canvas id="game" width="600" height="400"></canvas>
  <p>Move the yellow player with the arrow keys.</p>
  <p id="message"></p>
  <p id="points">Points: 0</p>
  <script src="script.js"></script>
</body>
</html>
```

FILE: script.js
```javascript
const enemy = { x: 0, y: 20, width: 40, height: 20, right: 3 };
let shots = [];
let points = 0;

function touches(one, other) {
  return one.x < other.x + other.width && one.x + one.width > other.x && one.y < other.y + other.height && one.y + one.height > other.y;
}

function shoot() {
  shots.push({ x: player.x + 12, y: player.y, width: 6, height: 12 });
}

function step() {
  if (!running) return;
  movePlayer();
  enemy.x += enemy.right;
  if (enemy.x < 0 || enemy.x > WIDTH - 40) enemy.right = -enemy.right;
  shots.forEach((shot) => (shot.y -= 7));
  const hits = shots.filter((shot) => touches(shot, enemy)).length;
  if (hits) {
    points += hits;
    find('points').textContent = `Points: ${points}`;
  }
  shots = shots.filter((shot) => shot.y > -12 && !touches(shot, enemy));
  draw();
}

function draw() {
  box('background', 0, 0, WIDTH, HEIGHT, '#2a2845');
  box('player', player.x, player.y, player.width, player.height, '#ffd166');
  box('enemy', enemy.x, enemy.y, 40, 20, '#ef476f');
  shots.forEach((shot) => box('shot', shot.x, shot.y, 6, 12, 'white'));
}

addEventListener('keydown', (event) => {
  if (event.key === ' ') shoot();
});
```

I added it.
