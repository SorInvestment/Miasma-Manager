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
const apple = { x: 100, y: 0, width: 20, height: 20 };
let points = 0;

function touches(one, other) {
  return one.x < other.x + other.width && one.x + one.width > other.x && one.y < other.y + other.height && one.y + one.height > other.y;
}

function newApple() {
  apple.x = Math.random() * (WIDTH - 20);
  apple.y = 0;
}

function step() {
  if (!running) return;
  movePlayer();
  apple.y += 3;
  if (touches(player, apple)) {
    points += 1;
    find('points').textContent = `Points: ${points}`;
    newApple();
  }
  if (apple.y > HEIGHT) newApple();
  draw();
}

function draw() {
  box('background', 0, 0, WIDTH, HEIGHT, '#2a2845');
  box('player', player.x, player.y, player.width, player.height, '#ffd166');
  box('apple', apple.x, apple.y, 20, 20, '#ef476f');
}
```

I added it.
