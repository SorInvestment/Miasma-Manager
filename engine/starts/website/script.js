const find = (id) => document.getElementById(id);

/** A colored picture with its name on it, until you have a real one. */
function drawPicture(name) {
  const color = `hsl(${[...name].reduce((sum, letter) => sum + letter.charCodeAt(0) * 7, 0) % 360} 45% 45%)`;
  const text = name.replace(/[&<>]/g, '');
  return `data:image/svg+xml,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="320" height="200"><rect width="320" height="200" fill="${color}"/><text x="160" y="105" fill="white" font-family="sans-serif" font-size="18" text-anchor="middle">${text}</text></svg>`)}`;
}

/** Every <img alt="Its name"> without a file gets such a picture. */
function showPictures() {
  for (const picture of document.querySelectorAll('img:not([src])')) picture.src = drawPicture(picture.alt);
}

/** The menu shows which part of the page was chosen. */
function markMenu(event) {
  for (const link of find('menu').querySelectorAll('a')) link.style.fontWeight = link === event.target ? 'bold' : '';
}

find('menu').onclick = markMenu;
showPictures();
