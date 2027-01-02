FILE: script.js
```javascript
let speaker;

function beep() {
  speaker ??= new AudioContext();
  const sound = speaker.createOscillator();
  sound.connect(speaker.destination);
  sound.start();
  sound.stop(speaker.currentTime + 0.05);
}

function hit(way) {
  ball.right = Math.abs(ball.right) * way;
  beep();
}
```
