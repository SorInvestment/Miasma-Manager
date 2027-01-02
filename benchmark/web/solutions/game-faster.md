FILE: script.js
```javascript
function hit(way) {
  ball.right = Math.min(Math.abs(ball.right) * 1.05, 9) * way;
}
```
