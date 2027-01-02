FILE: script.js
```javascript
function showTotals() {
  const names = [...find('category').options].map((option) => option.text);
  const lines = names.map((name) => `${name}: ${money(total(entries.filter((entry) => entry.category === name)))}`);
  const month = new Date().toLocaleDateString('en-CA').slice(0, 7);
  const now = `This month: ${money(total(entries.filter((entry) => entry.date.startsWith(month))))}`;
  find('totals').replaceChildren(...[...lines, now, `Everything: ${money(total(entries))}`].map(makeLine));
}
```

I added a line for this month.
