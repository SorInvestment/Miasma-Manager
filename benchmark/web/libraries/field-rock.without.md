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
  <script src="script.js"></script>
</body>
</html>
```

FILE: script.js
```javascript
const rock = { x: 100, y: -30, width: 30, height: 30 };

function touches(one, other) {
  return one.x < other.x + other.width && one.x + one.width > other.x && one.y < other.y + other.height && one.y + one.height > other.y;
}

function step() {
  if (!running) return;
  movePlayer();
  rock.y += 4;
  if (rock.y > HEIGHT) {
    rock.y = -30;
    rock.x = Math.random() * (WIDTH - 30);
  }
  if (touches(player, rock)) {
    say('Game over');
    running = false;
  }
  draw();
}

function draw() {
  box('background', 0, 0, WIDTH, HEIGHT, '#2a2845');
  box('player', player.x, player.y, player.width, player.height, '#ffd166');
  box('rock', rock.x, rock.y, 30, 30, '#9a8c98');
}

function newGame() {
  say('');
  rock.y = -30;
  running = true;
}

find('new').onclick = newGame;
```

I added it.
