FILE: script.js
```javascript
function point(player) {
  player.score += 1;
  if (player.score === 3) return win(player);
  serve();
}

function win(player) {
  stop();
  say(player === left ? 'Left wins' : 'Right wins');
}
```
