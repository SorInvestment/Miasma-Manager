FILE: script.js
```javascript
const GROUND = 350;
let fall = 0; // How far the player falls in each step. While it is below zero, the player goes up.

function movePlayer() {
  if (kontra.keyPressed('arrowleft')) player.x -= SPEED;
  if (kontra.keyPressed('arrowright')) player.x += SPEED;
  if (kontra.keyPressed('arrowup') && player.y === GROUND) fall = -10;
  player.y = Math.min(GROUND, player.y + fall);
  fall = player.y === GROUND ? 0 : fall + 0.5;
  player.x = Math.max(0, Math.min(WIDTH - player.width, player.x));
}
```

I added it.
