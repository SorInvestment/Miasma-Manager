FILE: script.js
```javascript
function showTotals() {
  const names = [...find('category').options].map((option) => option.text);
  const sums = names.map((name) => total(entries.filter((entry) => entry.category === name)));
  const lines = names.map((name, n) => `${name}: ${money(sums[n])}`);
  if (entries.length) lines.push(`Most: ${names[sums.indexOf(Math.max(...sums))]}`);
  find('totals').replaceChildren(...[...lines, `Everything: ${money(total(entries))}`].map(makeLine));
}
```

I added a line with the category that costs the most.
