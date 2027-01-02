The page already loads Kontra. Never load it again. Its commands are in kontra, and the game uses them already.

Everything that moves is a sprite. Give each one a name:

const star = kontra.Sprite({ name: 'star', x: 100, y: 0, width: 20, height: 20, color: '#ffd166', dx: 0, dy: 3 });

- x and y are its left upper corner. dx and dy say how far it moves in each step, 60 times in a second.
- star.update() moves it by dx and dy. star.render() draws it. Call the first one in update(), and the second one in render().
- A sprite that isn't drawn in render() is gone from the screen.
- kontra.collides(player, star) is true while the two touch.
- kontra.keyPressed('space') is true while a key is down. Others are 'arrowleft', 'arrowright', 'arrowup', 'arrowdown', and letters such as 'a'.
- kontra.onKey('space', () => shoot()) runs something once for each press.
- Some numbers by chance: kontra.randInt(0, 580).
- loop.stop() stops the game, and loop.start() goes on. loop.isStopped says which.
- The field is 600 wide and 400 high.

Several of the same kind go into a list:

let stars = [];

function addStar() {
  stars.push(kontra.Sprite({ name: 'star', x: kontra.randInt(0, 580), y: 0, width: 20, height: 20, color: 'white', dy: 2 }));
}

In update():
  stars.forEach((star) => star.update());
  stars = stars.filter((star) => star.y < 400 && !kontra.collides(player, star));

In render():
  stars.forEach((star) => star.render());

Something that happens every second: count the steps in update(), and do it when steps % 60 === 0.
Show points and messages in a text element of the page, and not on the field.
