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
  <script src="kontra.js"></script>
  <script src="script.js"></script>
</body>
</html>
```

FILE: script.js
```javascript
const apple = kontra.Sprite({ name: 'apple', x: kontra.randInt(0, 580), y: 0, width: 20, height: 20, color: '#ef476f', dy: 3 });
let points = 0;

function newApple() {
  apple.x = kontra.randInt(0, 580);
  apple.y = 0;
}

function update() {
  movePlayer();
  apple.update();
  if (kontra.collides(player, apple)) {
    points += 1;
    find('points').textContent = `Points: ${points}`;
    newApple();
  }
  if (apple.y > HEIGHT) newApple();
}

function render() {
  player.render();
  apple.render();
}
```

I added it.
