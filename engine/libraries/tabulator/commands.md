The page already loads Tabulator and its styles. Never load them again. This is how you show a table with it.

index.html needs an empty element for the table: <div id="table"></div>

script.js needs a variable near the top, and a function that makes the table. Call that function in show(), so that the table is always up to date.

let table;

function showTable() {
  table?.destroy();
  table = new Tabulator('#table', {
    layout: 'fitColumns',
    data: prices.map((one) => ({ ...one, one })),
    columns: [
      { title: 'Name', field: 'name' },
      { title: 'Price', field: 'price', sorter: 'number', formatter: (cell) => money(cell.getValue()) },
    ],
  });
}

- data is a list of objects. Each one is a row, such as { name: 'Milk', price: 2.5 }. field is the name of the value in it, and title is what the person reads.
- Show only some rows: give it fewer, as in data: prices.filter((one) => one.price > 2).
- A click on the title of a column sorts by it. That works by itself.
- The order at the start: initialSort: [{ column: 'price', dir: 'desc' }]. Write 'asc' for the other way.
- A sum in the last line: add bottomCalc: 'sum' to the column, and bottomCalcFormatter: (cell) => money(cell.getValue()).
- Only some rows at a time: pagination: true, paginationSize: 10. It brings its own buttons First, Prev, Next, and Last.
- A cell that a person can change after a click on it: add editor: 'number' or editor: 'input' to its column. The table has copies of your entries, so write the new value into your own one:
  cellEdited: (cell) => { cell.getData().one.price = Number(cell.getValue()); setTimeout(save); }
  That line also belongs to the column. one is the entry that the row was made from.
