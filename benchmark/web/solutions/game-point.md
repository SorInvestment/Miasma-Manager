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

function point(player) {
  player.score += 1;
  beep();
  serve();
}
```
