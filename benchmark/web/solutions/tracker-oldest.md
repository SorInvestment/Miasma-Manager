FILE: script.js
```javascript
let oldestFirst = false;

function showList() {
  const sorted = [...entries].sort((a, b) => (oldestFirst ? a.date.localeCompare(b.date) : b.date.localeCompare(a.date)));
  find('list').replaceChildren(...sorted.map(makeRow));
}

const turn = document.createElement('button');
turn.textContent = 'Oldest first';
turn.onclick = () => {
  oldestFirst = true;
  show();
};
find('list').before(turn);
```

I added the button above the list.
