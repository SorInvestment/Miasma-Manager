FILE: script.js
```javascript
function showMonths() {
  const months = [...new Set(payments.map((payment) => payment.date.slice(0, 7)))].sort();
  find('months').replaceChildren(...months.map((month) => {
    const some = payments.filter((payment) => payment.date.startsWith(month));
    const came = total(some.filter((payment) => payment.cents > 0)), went = -total(some.filter((payment) => payment.cents < 0));
    return makeLine(month, `In: ${dollars(came)}`, `Out: ${dollars(went)}`, `Left: ${dollars(came - went)}`, went > 100000 ? 'Expensive' : '');
  }));
}
```
