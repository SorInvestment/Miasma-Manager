const find = (id) => document.getElementById(id);
// All money is counted in whole cents, so nothing gets lost by rounding. Money that went out is below zero.
let payments = JSON.parse(localStorage.getItem('payments') ?? '[]');

function save() {
  localStorage.setItem('payments', JSON.stringify(payments));
  show();
}

function say(text) {
  find('message').textContent = text;
}

/** 123456 is $1,234.56 */
function dollars(cents) {
  const text = (Math.abs(cents) / 100).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  return `${cents < 0 ? '-' : ''}$${text}`;
}

/** What a loan costs each month, in cents. yearlyRate is in percent, such as 5.5. */
function monthlyPayment(cents, yearlyRate, months) {
  const rate = yearlyRate / 100 / 12;
  return Math.round(rate ? (cents * rate) / (1 - (1 + rate) ** -months) : cents / months);
}

function total(some) {
  return some.reduce((sum, payment) => sum + payment.cents, 0);
}

/* ---------- reading a bank file ---------- */

/** The cells of one line. A cell in quotes can have commas in it. */
function splitLine(line) {
  const cells = line.match(/("([^"]|"")*"|[^,]*)(,|$)/g) ?? [];
  return cells.map((cell) => cell.replace(/,$/, '').trim().replace(/^"(.*)"$/, '$1').replaceAll('""', '"').trim());
}

/** "$1,234.56" is 123456. Anything that isn't an amount is null. */
function readCents(text) {
  const plain = text.replace(/[$,\s]/g, ''), number = plain.replace(/[()+-]/g, '');
  if (!/^\d*\.?\d+$|^\d+\.$/.test(number)) return null;
  return Math.round(Number(number) * 100) * (/^\(.*\)$|^-|-$/.test(plain) ? -1 : 1);
}

/** 1/5/2026 and 2026-01-05 are both 2026-01-05. Anything else is null. */
function readDate(text) {
  const [, month, day, year] = text.match(/^(\d{1,2})[/-](\d{1,2})[/-](\d{4}|\d\d)$/) ?? [];
  const date = year ? `${year.padStart(4, '20')}-${month.padStart(2, '0')}-${day.padStart(2, '0')}` : text.slice(0, 10);
  return /^\d{4}-\d\d-\d\d$/.test(date) && !Number.isNaN(Date.parse(date)) ? date : null;
}

/** Where a line says date, description, and amount. Any other line gives null. */
function findColumns(cells) {
  const where = (name) => cells.findIndex((cell) => name.test(cell));
  const columns = { date: where(/date/i), text: where(/description|payee|merchant|details|memo|^name$/i), amount: where(/^(transaction )?amount/i), out: where(/debit|withdrawal/i), in: where(/credit|deposit/i) };
  const money = columns.amount >= 0 || (columns.out >= 0 && columns.in >= 0);
  return columns.date >= 0 && columns.text >= 0 && money ? columns : null;
}

function readPayment(cells, columns) {
  const date = readDate(cells[columns.date] ?? ''), cents = (column) => readCents(cells[column] ?? '');
  const went = cents(columns.out), came = cents(columns.in);
  const amount = columns.amount >= 0 ? cents(columns.amount) : went === null && came === null ? null : Math.abs(came ?? 0) - Math.abs(went ?? 0);
  return date && amount !== null ? { date, text: cells[columns.text] ?? '', cents: amount } : null;
}

/** All payments in a file, and how many lines it couldn't read. Lines above the column names don't count. */
function readFile(text) {
  const lines = text.split(/\r?\n/).filter((line) => line.replace(/[,\s]/g, '')).map(splitLine);
  const top = lines.findIndex(findColumns);
  if (top < 0) return null;
  const found = lines.slice(top + 1).map((cells) => readPayment(cells, findColumns(lines[top])));
  return { payments: found.filter(Boolean), skipped: found.filter((payment) => !payment).length };
}

async function openFile() {
  const [file] = find('file').files;
  if (!file) return;
  const read = readFile(await file.text());
  if (!read) return say("I can't read this file. It needs columns for the date, the description, and the amount.");
  if (!read.payments.length) return say('There are no payments in this file.');
  say(read.skipped ? `Lines I could not read: ${read.skipped}` : '');
  payments = read.payments;
  save();
}

/* ---------- what the page shows ---------- */

function makeLine(...parts) {
  const line = document.createElement('li');
  for (const part of parts) line.append(Object.assign(document.createElement('span'), { textContent: part }));
  return line;
}

/** One line for each month, such as 2026-01, with what came in, what went out, and what is left. */
function showMonths() {
  const months = [...new Set(payments.map((payment) => payment.date.slice(0, 7)))].sort();
  find('months').replaceChildren(...months.map((month) => {
    const some = payments.filter((payment) => payment.date.startsWith(month));
    const came = total(some.filter((payment) => payment.cents > 0)), went = -total(some.filter((payment) => payment.cents < 0));
    return makeLine(month, `In: ${dollars(came)}`, `Out: ${dollars(went)}`, `Left: ${dollars(came - went)}`);
  }));
}

function showPayments() {
  const newestFirst = [...payments].sort((a, b) => b.date.localeCompare(a.date));
  find('list').replaceChildren(...newestFirst.map((payment) => makeLine(payment.date, payment.text, dollars(payment.cents))));
}

function show() {
  showMonths();
  showPayments();
}

find('file').onchange = openFile;
show();
