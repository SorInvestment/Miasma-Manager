FILE: index.html
```html
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width">
  <title>My website</title>
  <link rel="stylesheet" href="style.css">
</head>
<body>
  <header>
    <h1>My website</h1>
    <nav id="menu">
      <a href="#about">About</a>
      <a href="#offer">What I offer</a>
      <a href="#contact">Contact</a>
    </nav>
  </header>
  <main>
    <section id="about">
      <h2>About</h2>
      <p>Welcome! Here you can say who you are and what you do.</p>
      <img alt="A picture of my place">
      <button id="more">Read more</button>
      <p id="story"></p>
    </section>
    <section id="offer">
      <h2>What I offer</h2>
      <ul>
        <li>The first thing</li>
        <li>The second thing</li>
      </ul>
    </section>
    <section id="contact">
      <h2>Contact</h2>
      <p>Phone: 555-0100</p>
      <p>Email: hello@example.com</p>
    </section>
  </main>
  <script src="script.js"></script>
</body>
</html>
```
FILE: script.js
```javascript
function showMore() {
  find('story').textContent = 'I started in 2009.';
}

find('more').onclick = showMore;
```
