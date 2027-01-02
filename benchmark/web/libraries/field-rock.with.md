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
  <button id="new">New game</button>
  <script src="kontra.js"></script>
  <script src="script.js"></script>
</body>
</html>
```

FILE: script.js
```javascript
const rock = kontra.Sprite({ name: 'rock', x: 100, y: -30, width: 30, height: 30, color: '#9a8c98', dy: 4 });

function update() {
  movePlayer();
  rock.update();
  if (rock.y > HEIGHT) {
    rock.y = -30;
    rock.x = kontra.randInt(0, 570);
  }
  if (kontra.collides(player, rock)) {
    say('Game over');
    loop.stop();
  }
}

function render() {
  player.render();
  rock.render();
}

function newGame() {
  say('');
  rock.y = -30;
  loop.start();
}

find('new').onclick = newGame;
```

I added it.
