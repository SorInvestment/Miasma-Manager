The page already loads sql.js, which is the database SQLite. Never load it again. This is how you ask it something.

It starts a moment after the page. So open it once at the end of script.js, and call show() again when it is ready:

let db; // Write this near the top.

initSqlJs().then((SQL) => {
  db = new SQL.Database();
  db.run('CREATE TABLE prices (name TEXT, price REAL)');
  show();
});

The entries stay in localStorage as before. Copy them into the database before every question:

function fillDatabase() {
  db.run('DELETE FROM prices');
  for (const one of prices) db.run('INSERT INTO prices VALUES (?, ?)', [one.name, one.price]);
}

function ask(question, values = []) {
  const [answer] = db.exec(question, values);
  return answer ? answer.values : []; // A list of rows, and each row is a list: [['Milk', 2.5], ['Bread', 4]]
}

function showPrices() {
  if (!db) return; // It isn't ready yet.
  fillDatabase();
  const rows = ask('SELECT name, SUM(price) FROM prices WHERE price > ? GROUP BY name ORDER BY 2 DESC LIMIT 3', [1]);
  find('prices').replaceChildren(...rows.map(([name, sum]) => makeLine(`${name}: ${money(sum)}`)));
}

- Put values into a question with ? and a list, never with + or ${}. Otherwise, a name such as O'Brien breaks it.
- answer.columns has the names of the columns.
- A wrong question throws an error. Catch it, and show error.message on the page.
- Dates are texts such as '2026-01-05'. The month of one is substr(date, 1, 7).
- After a command that changes the table, read all rows again with ask('SELECT ...'), and put them into your own list: prices.splice(0, prices.length, ...rows.map(([name, price]) => ({ name, price }))). Then save.
