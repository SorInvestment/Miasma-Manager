FILE: script.js
```javascript
let coins = [1, 2, 3, 4, 5].map((number) => ({ name: `coin ${number}`, x: number * 100 - 20, y: number % 2 ? 80 : 200, width: 16, height: 16 }));

function touches(one, other) {
  return one.x < other.x + other.width && one.x + one.width > other.x && one.y < other.y + other.height && one.y + one.height > other.y;
}

function step() {
  if (!running) return;
  movePlayer();
  coins = coins.filter((coin) => !touches(player, coin));
  if (coins.length === 0) say('You win');
  draw();
}

function draw() {
  box('background', 0, 0, WIDTH, HEIGHT, '#2a2845');
  box('player', player.x, player.y, player.width, player.height, '#ffd166');
  coins.forEach((coin) => box(coin.name, coin.x, coin.y, 16, 16, '#06d6a0'));
}
```

I added it.
