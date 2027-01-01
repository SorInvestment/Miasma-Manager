FILE: script.js
```javascript
function showAverage() {
  const lines = entries.length ? [makeLine(`Average: ${money(total(entries) / entries.length)}`)] : [];
  find('totals').append(...lines);
}

function show() {
  showList();
  showTotals();
  showAverage();
}
```

I changed only what this needs.
