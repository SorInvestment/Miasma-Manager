FILE: script.js
```javascript
const onlyFood = document.createElement('button');
onlyFood.textContent = 'Only Food';
onlyFood.onclick = () => {
  onlyFood.textContent = onlyFood.textContent === 'Only Food' ? 'Show all' : 'Only Food';
  show();
};
find('list').before(onlyFood);

function showList() {
  const some = entries.filter((entry) => onlyFood.textContent === 'Only Food' || entry.category === 'Food');
  const newestFirst = some.sort((a, b) => b.date.localeCompare(a.date));
  find('list').replaceChildren(...newestFirst.map(makeRow));
}
```

I added the button above the list.
