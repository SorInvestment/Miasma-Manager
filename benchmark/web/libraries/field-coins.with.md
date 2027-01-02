FILE: script.js
```javascript
let coins = [1, 2, 3, 4, 5].map((number) => kontra.Sprite({ name: `coin ${number}`, x: number * 100 - 20, y: number % 2 ? 80 : 200, width: 16, height: 16, color: '#06d6a0' }));

function update() {
  movePlayer();
  coins = coins.filter((coin) => !kontra.collides(player, coin));
  if (coins.length === 0) say('You win');
}

function render() {
  player.render();
  coins.forEach((coin) => coin.render());
}
```

I added it.
