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
const enemy = kontra.Sprite({ name: 'enemy', x: 0, y: 20, width: 40, height: 20, color: '#ef476f', dx: 3 });
let shots = [];
let points = 0;

function shoot() {
  shots.push(kontra.Sprite({ name: 'shot', x: player.x + 12, y: player.y, width: 6, height: 12, color: 'white', dy: -7 }));
}

function update() {
  movePlayer();
  enemy.update();
  if (enemy.x < 0 || enemy.x > WIDTH - 40) enemy.dx = -enemy.dx;
  shots.forEach((shot) => shot.update());
  const hits = shots.filter((shot) => kontra.collides(shot, enemy)).length;
  if (hits) {
    points += hits;
    find('points').textContent = `Points: ${points}`;
  }
  shots = shots.filter((shot) => shot.y > -12 && !kontra.collides(shot, enemy));
}

function render() {
  player.render();
  enemy.render();
  shots.forEach((shot) => shot.render());
}

kontra.onKey('space', shoot);
```

I added it.
