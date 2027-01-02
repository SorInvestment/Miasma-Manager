// Uses a page the way a person does. The page is locked into a frame, where it can't load, send, or save anything itself.

/** What a locked page may use: its own code, styles, and pictures. The page around it also needs a rule against other addresses in its frames. */
const RULES = "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: blob:; media-src data: blob:; font-src data:; form-action 'none'; base-uri 'none'";
// Every use starts on the same day, so its result never depends on the day. West of London, it is late in the evening, and east of it, just after midnight.
// Then another day has the date of toISOString(), and a page that takes it for today can't pass.
const AWAY = new Date(2026, 0, 15).getTimezoneOffset(), BEGAN = new Date(2026, 0, 15, AWAY > 0 ? 22 : AWAY < 0 ? 0 : 15, 10).getTime();

/** Get the work from the engine, and report every result as soon as it is there. After a page that got stuck, the rest is done in a new window. */
export async function work() {
  const { uses, limit } = await (await fetch('work')).json();
  for (let n = 0, result; n < uses.length && !result?.stopped; n++) {
    result = await use(uses[n], limit);
    await fetch('result', { method: 'POST', body: JSON.stringify(result) });
  }
  document.querySelector('p').textContent = 'Finished. You can close this page.';
  close();
}

/** Do the steps in order, up to the first problem. Opening the page again gives it a new frame, but keeps what it saved. Until the step "update", it is the page before. */
export async function use({ page, before = page, steps, saved = {}, now = BEGAN, width = 1000 }, limit) {
  const late = performance.now() + limit * 1000, errors = new Set();
  for (let start = { steps, from: 0, saved, now }; ;) {
    const report = await visit(before, start, late - performance.now(), width);
    for (const error of report.errors ?? []) errors.add(error);
    if (report.next?.updated) {
      before = page;
      errors.clear();
    }
    if (!report.next) return { problem: null, screen: '', ...report, errors: [...errors] };
    start = { steps, now, ...report.next };
  }
}

/** A frame that its page can't leave. */
function lock(may = '') {
  const frame = document.createElement('iframe');
  frame.setAttribute('sandbox', `allow-scripts allow-forms ${may}`);
  return frame;
}

/** Everything that goes into the frame: the rules, the code below with what it is given, and the page. */
function write(page, given) {
  const top = `<!DOCTYPE html><meta http-equiv="Content-Security-Policy" content="${RULES}"><script>(${inside})(`;
  return `${top}${JSON.stringify({ ...given, above: top.split('\n').length - 1 }).replaceAll('<', '\\u003c')})</script>${page}`;
}

function visit(page, start, left, width) {
  return new Promise((finish) => {
    const secret = crypto.randomUUID(), frame = lock();  // A page that doesn't know the secret can't report a result itself.
    const end = (report) => {
      clearTimeout(late);
      removeEventListener('message', hear);
      removeEventListener('securitypolicyviolation', leave);
      frame.remove();
      finish(report);
    };
    const hear = ({ data }) => { if (data?.secret === secret) end(data.report); };
    const leave = ({ effectiveDirective: rule }) => { if (rule === 'frame-src') end({ problem: 'The page tried to open another address. A project has to stay on its own page.' }); };
    const late = setTimeout(() => end({ problem: 'It was still busy when its time was up, so it was stopped. Look for a loop that never ends.', stopped: true }), left);
    addEventListener('message', hear);
    addEventListener('securitypolicyviolation', leave);
    frame.style.cssText = `position: fixed; left: 0; top: 4em; width: ${width}px; height: 700px; border: 0; background: white`;
    frame.srcdoc = write(page, { ...start, secret });
    document.body.append(frame);
  });
}

/** Lock a page in for the player. hear gets every step they take on it, and everything the page saves. */
export function show(page, saved, hear) {
  const secret = crypto.randomUUID(), frame = lock('allow-modals'), open = () => { frame.srcdoc = write(page, { saved, secret, live: true }); };
  addEventListener('message', function listen({ data }) {
    if (data?.secret !== secret) return frame.isConnected || removeEventListener('message', listen);  // The last report can still come after the page is closed.
    saved = data.report.saved ?? saved;
    if (!data.report.again) hear(data.report);
    else if (frame.isConnected) open();
  });
  open();
  return frame;
}

/** Add a step to the ones before. Typing into a field is one step, no matter how many keys it takes. */
export function note(steps, did) {
  const last = steps.at(-1);
  if (did.do === 'type' && last?.do === 'type' && last.into === did.into && last.near === did.near) steps.pop();
  steps.push(did);
}

/** Runs inside the frame, before any code of the page. It goes there as text, so it can't use anything from outside. */
function inside({ steps, from, saved: kept, now: began, list: listBefore, memo = {}, other, secret, above, live }) {
  document.currentScript.remove();  // The page must not find out what will be checked.
  const outer = parent, errors = [], said = [], wrote = [];
  const tell = (report) => outer.postMessage({ secret, report }, '*');
  const wrong = (text, line = 0) => { const error = line > above ? `${text} (line ${line - above})` : text; if (!errors.includes(error)) errors.push(error); };
  addEventListener('error', ({ message, lineno }) => wrong(`The page has an error: ${message}`, lineno));
  addEventListener('unhandledrejection', ({ reason }) => wrong(`The page has an error: ${reason?.message ?? reason}`));
  addEventListener('securitypolicyviolation', ({ blockedURI }) => wrong(`The page tried to load ${blockedURI}. Everything it needs has to be in its own files.`));

  /* ---------- what a locked page doesn't have ---------- */

  function storage(values, changed) {
    const change = (act) => (...given) => { act(...given); changed(); };
    const methods = {
      getItem: (key) => values.get(`${key}`) ?? null, key: (n) => [...values.keys()][n] ?? null, clear: change(() => values.clear()),
      setItem: change((key, value) => values.set(`${key}`, `${value}`)), removeItem: change((key) => values.delete(`${key}`)),
    };
    return new Proxy(methods, {
      get: (_, key) => (key === 'length' ? values.size : methods[key] ?? values.get(key)), set: (_, key, value) => (methods.setItem(key, value), true),
      has: (_, key) => key in methods || values.has(key), deleteProperty: (_, key) => (methods.removeItem(key), true), ownKeys: () => [...values.keys()],
      getOwnPropertyDescriptor: (_, key) => (values.has(key) ? { value: values.get(key), writable: true, enumerable: true, configurable: true } : undefined),
    });
  }
  const saved = new Map(Object.entries(kept));
  Object.defineProperty(window, 'localStorage', { value: storage(saved, () => live && tell({ saved: Object.fromEntries(saved) })) });
  Object.defineProperty(window, 'sessionStorage', { value: storage(new Map(), () => {}) });  // This one is lost when a page is closed.

  /* ---------- what a game draws, and whether it can be heard ---------- */

  // Nothing can read a drawing. So every part that gets a name, every text, and every sound is written down on its way out.
  const drawings = new Map();
  let sounds = 0;
  if (!live) {
    const Pen = CanvasRenderingContext2D.prototype, watch = (object, name, see) => { const real = object[name]; object[name] = function (...given) { see(this, ...given); return real.apply(this, given); }; };
    const blank = () => ({ parts: {}, texts: new Map(), boxes: [], lines: [], slices: [] }), on = (pen) => drawings.get(pen.canvas) ?? drawings.set(pen.canvas, blank()).get(pen.canvas);
    // A drawing can be moved or made larger as a whole, so only the place where something lands counts.
    const place = (pen, x, y) => { const { a, b, c, d, e, f } = pen.getTransform(); return { x: a * x + c * y + e, y: b * x + d * y + f }; };
    const around = (points) => { const [xs, ys] = [points.map(({ x }) => x), points.map(({ y }) => y)], x = Math.min(...xs), y = Math.min(...ys); return { x, y, width: Math.max(...xs) - x, height: Math.max(...ys) - y }; };
    const mark = (pen, points, fills = false) => {
      const box = around(points.map(([x, y]) => place(pen, x, y)));
      if (fills && box.x <= 0 && box.y <= 0 && box.x + box.width >= pen.canvas.width && box.y + box.height >= pen.canvas.height) drawings.set(pen.canvas, blank());
      else if (pen.part) on(pen).parts[pen.part] = { x: box.x + box.width / 2, y: box.y + box.height / 2 };
      on(pen).boxes.push(box);
      pen.part = '';
    };
    for (const name of ['fillRect', 'clearRect']) watch(Pen, name, (pen, x, y, width, height) => mark(pen, [[x, y], [x + width, y + height]], true));
    watch(Pen, 'arc', (pen, x, y, size) => mark(pen, [[x - size, y - size], [x + size, y + size]]));
    watch(Pen, 'fillText', (pen, text, x, y) => { const at = place(pen, x, y); on(pen).texts.set(`${Math.round(at.x)} ${Math.round(at.y)}`, `${text}`); });
    // A chart can be one long path. Its corners say how high a line goes, how long a bar is, and how big a slice is.
    const paths = new WeakMap(), path = (one) => paths.get(one) ?? paths.set(one, []).get(one);
    watch(Pen, 'beginPath', (pen) => paths.set(pen, []));
    for (const kind of [Pen, Path2D.prototype]) {
      const go = (one, x, y, more) => path(one).push({ ...(one.getTransform ? place(one, x, y) : { x, y }), ...more });
      for (const name of ['moveTo', 'lineTo']) watch(kind, name, go);
      watch(kind, 'quadraticCurveTo', (one, _x, _y, x, y) => go(one, x, y));
      watch(kind, 'bezierCurveTo', (one, _x1, _y1, _x2, _y2, x, y) => go(one, x, y));
      for (const name of ['rect', 'roundRect']) watch(kind, name, (one, x, y, width, height) => { go(one, x, y); go(one, x + width, y + height); });
      watch(kind, 'arc', (one, x, y, size, from, to) => { go(one, x - size, y - size, { size, turn: Math.min(Math.abs(to - from) / (2 * Math.PI), 1) }); go(one, x + size, y + size, { size }); });
    }
    const done = (pen, one) => (one instanceof Path2D ? path(one).map((point) => ({ ...point, ...place(pen, point.x, point.y) })) : path(pen));
    // What is outside of this part isn't drawn. A chart that doesn't start at zero cuts its bars off like that.
    const cuts = new WeakMap(), cut = (pen) => cuts.get(pen) ?? cuts.set(pen, [null]).get(pen);
    const trim = (pen, box) => {
      const [edge] = cut(pen);
      if (!edge) return box;
      const x = Math.max(box.x, edge.x), y = Math.max(box.y, edge.y);
      return { x, y, width: Math.max(0, Math.min(box.x + box.width, edge.x + edge.width) - x), height: Math.max(0, Math.min(box.y + box.height, edge.y + edge.height) - y) };
    };
    watch(Pen, 'save', (pen) => cut(pen).unshift(cut(pen)[0]));
    watch(Pen, 'restore', (pen) => void (cut(pen).length > 1 && cut(pen).shift()));
    watch(Pen, 'clip', (pen, one) => { const points = done(pen, one); if (points.length) cut(pen)[0] = trim(pen, around(points)); });
    watch(Pen, 'fill', (pen, one) => {
      const points = done(pen, one), largest = Math.max(...points.map(({ size }) => size ?? 0));
      if (points.length) on(pen).boxes.push(trim(pen, around(points)));
      if (largest) on(pen).slices.push(points.reduce((sum, { size, turn }) => sum + (size === largest && turn || 0), 0));
    });
    watch(Pen, 'stroke', (pen, one) => void on(pen).lines.push(done(pen, one).filter(({ size }) => !size)));
    watch(AudioScheduledSourceNode.prototype, 'start', () => sounds++);
    HTMLMediaElement.prototype.play = async () => void sounds++;
    let luck = 7;
    Math.random = () => (luck = (luck * 16807) % 2147483647) / 2147483647;  // The same game every time.
  }
  /** The texts of a drawing, without the numbers along the side of a chart. Those are no entries, and one of them can be the same number by chance. */
  function written(one) {
    const all = [...one?.texts ?? []].map(([at, text]) => { const [x, y] = at.split(' ').map(Number); return { x, y, text, is: number(text.trim()) }; }), scale = new Set();
    for (const [same, along] of [['x', 'y'], ['y', 'x']]) for (const first of all) {
      const row = all.filter((other) => other[same] === first[same] && !Number.isNaN(other.is)).sort((a, b) => a[along] - b[along]), step = row[1]?.is - row[0]?.is;
      if (row.length > 2 && step && row.every(({ is }, n) => !n || Math.abs(is - row[n - 1].is - step) < 1e-6)) row.forEach((one) => scale.add(one));
    }
    return all.filter((one) => !scale.has(one)).map(({ text }) => text);
  }
  const parts = () => Object.assign({}, ...[...drawings.values()].map((one) => one.parts));
  function part(name) {
    const found = parts()[name];
    if (!found) throw new Error(`The game doesn't draw a part called '${name}'. It draws: ${Object.keys(parts()).join(', ') || 'nothing with a name'}. ${globalThis.kontra ? `Make it with kontra.Sprite({ name: '${name}', ... }), and call its render() in render().` : `Draw it with box('${name}', ...).`}`);
    return found;
  }

  /* ---------- the page the way a person sees it ---------- */

  const FIELDS = 'input:not([type=hidden], [type=button], [type=submit], [type=reset], [type=image]), select, textarea';
  const BUTTONS = 'button, a[href], summary, [onclick], [role=button], input:is([type=button], [type=submit], [type=reset])';
  const SENDS = 'button:not([type=button], [type=reset]), input[type=submit]';
  const words = (text) => (text ?? '').replace(/\s+/g, ' ').trim();
  const visible = (node) => node.checkVisibility({ visibilityProperty: true });
  const all = (kind) => [...document.querySelectorAll(kind)].filter(visible);

  /** The words that belong to a field. Without any, its name in the code. */
  function label(field) {
    const own = [...field.labels ?? []].map((node) => { const copy = node.cloneNode(true); copy.querySelectorAll('select, textarea').forEach((part) => part.remove()); return words(copy.textContent); });
    const alone = field.parentElement.querySelectorAll(FIELDS).length === 1 && field.parentElement.previousElementSibling;
    const near = [field.previousSibling, field.previousElementSibling ?? alone].find((node) => words(node?.textContent));
    const beside = !near || near.matches?.(`head, form, ${FIELDS}, ${BUTTONS}`) || near.querySelector?.(`${FIELDS}, ${BUTTONS}`) ? '' : words(near.textContent);
    const name = own.join(' ') || words(field.ariaLabel) || words(field.placeholder) || (beside.length < 40 && beside) || field.name || field.id || field.type;
    return name.replace(/\s*[:*]+$/, '');
  }
  const title = (button) => words(button.matches('input') ? button.value : button.innerText) || words(button.ariaLabel) || words(button.title);
  const ticks = (field) => ['checkbox', 'radio'].includes(field.type);
  const value = (field) => (field.matches('select') ? words(field.selectedOptions[0]?.text) : ticks(field) ? (field.checked ? 'yes' : 'no') : field.value);

  /** The page as lines of text. A button is (its name). With everything, a field is [its name: its value]. Otherwise, what someone typed doesn't count as shown. */
  function picture(top = document.body, everything = false) {
    const rows = [''], add = (text) => { rows[rows.length - 1] += text; };
    (function walk(node) {
      if (node.nodeType === Node.TEXT_NODE) return add(node.data.replace(/\s+/g, ' '));
      if (node.nodeType !== Node.ELEMENT_NODE || !visible(node) || node.matches('script, style, template')) return;
      const { display } = getComputedStyle(node), around = getComputedStyle(node.parentElement);
      const inRow = around.display.endsWith('flex') && !around.flexDirection.startsWith('column');
      const block = !inRow && !/^(inline|contents|table-cell)/.test(display) && !node.matches(`button, ${FIELDS}`);
      if (block || node.matches('br')) rows.push('');
      if (node.matches(FIELDS)) add(everything ? ` [${rows.at(-1).replace(/[\s:*]+$/, '').endsWith(label(node)) ? '' : `${label(node)}: `}${value(node)}] ` : ' ');
      else if (node.matches('button, input')) add(` (${title(node)}) `);
      else if (node.matches('canvas')) { add(' [a drawing] '); rows.push(...written(drawings.get(node)), ''); }
      else node.childNodes.forEach(walk);
      if (block) rows.push('');
      else if (inRow || display === 'table-cell') add(' ');
    })(top);
    return rows.map(words).filter(Boolean).join('\n');
  }

  const number = (text) => (/^-?[$€£]?-?\d[\d,]*(\.\d+)?$/.test(text) ? Number(text.replace(/[^\d.-]/g, '')) : NaN);
  /** Where a text first shows some words, a number, or a day. 10 is the same as $10.00, but 5 is not in 25, in 5.5, or in a date. */
  function where(text, part) {
    if (/^\d{4}-\d\d-\d\d$/.test(part)) return Math.min(...[part, ...spellings(part)].map((day) => whole(text, day)));
    if (!Number.isNaN(number(part))) return [...text.matchAll(/(?<![\d.-])-?[$€£]?-?\d[\d,]*(?:\.\d+)?(?!\d|-\d)/g)].find(([found]) => number(found) === number(part))?.index ?? Infinity;
    return whole(text, part);
  }
  function whole(text, part) {
    const exact = words(part).toLowerCase().replace(/[.*+?^${}()|[\]\\]/g, '\\$&').replaceAll(' ', '\\s+');
    return new RegExp(`${/^\d/.test(part) ? '(?<![\\d.,])' : ''}${exact}${/\d$/.test(part) ? '(?![.,]?\\d)' : ''}`).exec(text.toLowerCase())?.index ?? Infinity;
  }
  /** Other ways to write a day, such as Jan 5 or 1/5. */
  function spellings(part) {
    const date = new Date(`${part}T12:00`), [, month, day] = part.split('-');
    const named = ['short', 'long'].flatMap((length) => ['en-US', 'en-GB'].map((language) => date.toLocaleDateString(language, { month: length, day: 'numeric' })));
    return [...named, `${+month}/${+day}`, `${month}/${day}`, `${day}/${month}`, `${+day}.${+month}.`, `${day}.${month}.`];
  }
  const has = (text, part) => where(text, part) < Infinity;
  const lines = () => picture().split('\n').map((line) => line.trim()).filter(Boolean);

  /** The smallest part of the page that shows all of this. That is the list, without any totals or messages. */
  function together(texts) {
    const missing = texts.find((text) => !has(picture(), text));
    if (missing) throw new Error(`The page doesn't show "${missing}".`);
    let box = document.body;
    for (let part; (part = [...box.children].find((child) => visible(child) && texts.every((text) => has(picture(child), text)))); ) box = part;
    return picture(box);
  }

  /** How many steps up from a button the page shows some words. In a list, the button in the same row needs the fewest. */
  function away(node, text) {
    for (let up = 0, box = node; box !== document.documentElement; box = box.parentElement, up++) if (has(picture(box), text)) return up;
    return Infinity;
  }

  const note = (changes) => {
    for (const { target, addedNodes, type } of changes) {
      const text = words(type === 'characterData' ? target.data : [...addedNodes].map((node) => node.textContent).join(' '));
      const box = type === 'characterData' ? target.parentElement : target;
      if (text && box?.closest?.('body') && !box.closest('script, style')) wrote.push({ box, text });
    }
    wrote.splice(0, wrote.length - 500);
  };
  const watcher = new MutationObserver(note);
  if (!live) watcher.observe(document, { childList: true, subtree: true, characterData: true });
  const ALONE = 'Give it an element of its own in';  // The engine looks for these words.
  /** The page did show this, but something else took its place. Without these words, an agent looks for the mistake in the wrong line. */
  function lost(text) {
    note(watcher.takeRecords());
    const { box, text: once } = wrote.findLast((one) => has(one.text, text)) ?? {};
    if (!box?.isConnected || box === document.body || has(picture(box), text)) return '';
    const now = words(picture(box)).slice(0, 80), name = `<${box.localName}${box.id ? ` id="${box.id}"` : ''}>`;
    return ` It wrote "${once.slice(0, 80)}" into ${name}, but then ${now ? `"${now}" took its place` : 'that was emptied again'}. ${ALONE} index.html, such as <p id="${plain(text).replace(/[^\p{L}\p{N}]+/gu, '-')}"></p>.`;
  }

  /** What a person would miss: the titles of parts, menu items, buttons, and pictures. Not the text, because a change can say something in other words, and not the name of the page, because everyone writes their own. */
  const standing = () => [['h2, h3', 'the title'], ['a[href^="#"]', 'the menu item'], ['button', 'the button'], ['img, [role=img]', 'the picture']]
    .flatMap(([what, name]) => [...document.body.querySelectorAll(what)].filter(visible).map((one) => [name, words(one.alt ?? (one.textContent || one.ariaLabel || ''))]));

  const plain = (text) => words(text).toLowerCase().replace(/[^\p{L}\p{N}$% ]+/gu, '').trim();
  /** Find something by its name. "Add" also finds "Add expense". If several things have it, near says which one is meant. */
  function find(kind, name, near) {
    const naming = kind === FIELDS ? label : title, nodes = all(kind), want = plain(name);
    const ways = [(own) => own === words(name), (own) => plain(own) === want, (own) => plain(own).startsWith(want), (own) => plain(own).includes(want), (own) => plain(own).length > 2 && want.includes(plain(own))];
    const found = ways.slice(0, want ? 5 : 1).map((same) => nodes.filter((node) => same(naming(node)))).find(({ length }) => length);
    if (!found) throw new Error(`There is no ${kind === FIELDS ? 'field' : 'button'} "${name}". The page has: ${[...new Set(nodes.map(naming).filter(Boolean))].slice(0, 12).join(', ') || 'none'}.`);
    return near ? found.map((node) => [away(node, near), node]).sort(([a], [b]) => (a === b ? 0 : a - b))[0][1] : found[0];
  }

  const choices = (field) => [...field.options].filter((option) => option.value && !option.disabled).map((option) => words(option.text));
  const type = (field) => (field.matches('select') ? 'choice' : ticks(field) ? 'tick' : field.type === 'file' ? 'file' : field.type === 'range' ? 'number' : ['number', 'date', 'time', 'email', 'url'].includes(field.type) ? field.type : 'text');
  /** The fields that a person fills in to add an entry. If there are more forms, such as one for a budget, it is the one with the most fields. */
  function form() {
    const fields = (one) => all(FIELDS).filter((field) => field.form === one), [most] = all('form').filter((one) => one.querySelector(SENDS)).sort((a, b) => fields(b).length - fields(a).length);
    const limits = (field) => Object.fromEntries(['step', 'min', 'max'].filter((key) => type(field) === 'number' && field[key]).map((key) => [key, field[key]]));
    return (most ? fields(most) : all(FIELDS)).map((field) => ({ name: label(field), type: type(field), ...(type(field) === 'choice' && { choices: choices(field) }), ...limits(field) }));
  }

  // Without this, a link to a place on the page would leave it, because this page has no address of its own.
  addEventListener('click', (event) => {
    const link = event.target.closest?.('a[href^="#"]');
    if (!link) return;
    event.preventDefault();
    location.hash = link.hash;
  }, true);

  /* ---------- what the player does ---------- */

  if (live) {
    /** If several things have the same name, the words in its row say which one is meant. */
    const meant = (kind, naming, node) => {
      const twins = all(kind).filter((one) => one !== node && naming(one) === naming(node));
      if (!twins.length) return {};
      let row = node;
      while (!twins.some((twin) => row.parentElement.contains(twin))) row = row.parentElement;
      return { near: words(picture(row).replaceAll(`(${title(node)})`, '')) };
    };
    addEventListener('pagehide', () => tell({ again: true }));  // The page opens itself again, and needs what it has saved until now.
    addEventListener('input', ({ target, isTrusted }) => { if (isTrusted) tell({ did: { do: 'type', into: label(target), text: value(target), ...meant(FIELDS, label, target) } }); }, true);
    addEventListener('click', ({ target, isTrusted }) => { const button = target.closest?.(BUTTONS); if (isTrusted && button) tell({ did: { do: 'click', on: title(button), ...meant(BUTTONS, title, button) } }); }, true);
    return;
  }

  /* ---------- a clock that only moves when a step waits ---------- */

  // So 20 seconds take a moment, and a slow computer gets the same result as a fast one.
  let now = began, last = 0, frames = new Map();
  const timers = new Map(), drawn = new Promise(requestAnimationFrame), { port1, port2 } = new MessageChannel();
  const timer = (again) => (run, wait, ...values) => {
    const gap = Math.max(Number(wait) || 0, again ? 4 : 1);  // Browsers have shortest times like these too.
    timers.set(++last, { at: now + gap, gap, again, run: () => run(...values) });
    return last;
  };
  const forget = (id) => void timers.delete(id);
  Object.assign(window, {
    setTimeout: timer(false), setInterval: timer(true), clearTimeout: forget, clearInterval: forget,
    requestAnimationFrame: (draw) => (frames.set(++last, draw), last), cancelAnimationFrame: (id) => void frames.delete(id),
    Date: new Proxy(Date, {
      construct: (Real, parts) => new Real(...(parts.length ? parts : [now])), apply: (Real) => `${new Real(now)}`,
      get: (Real, key) => (key === 'now' ? () => Math.floor(now) : Real[key]),
    }),
  });
  performance.now = () => now - began;
  const breathe = () => new Promise((go) => { port1.onmessage = go; port2.postMessage(0); });  // Lets the browser do what it has put off.
  const safely = (run, ...values) => { try { run(...values); } catch (error) { reportError(error); } };

  async function pass(ms) {
    for (const end = now + ms; now < end;) {
      const next = Math.min(now + 1000 / 60, end), first = () => [...timers].filter(([, { at }]) => at <= next).sort(([, a], [, b]) => a.at - b.at)[0];
      for (let found; (found = first());) {
        const [id, one] = found;
        now = Math.max(now, one.at);
        if (one.again) one.at += one.gap; else timers.delete(id);
        safely(one.run);
      }
      now = next;
      const due = frames;
      frames = new Map();
      for (const draw of due.values()) safely(draw, now - began);
      await breathe();
    }
  }

  /* ---------- the steps ---------- */

  // What the page says outside of itself counts as shown. Nobody is there to answer, so every answer is yes.
  Object.assign(window, { alert: (text) => void said.push(`${text}`), confirm: (text) => said.push(`${text}`) > 0, prompt: (text) => (said.push(`${text}`), '') });
  addEventListener('invalid', ({ target }) => said.push(target.validationMessage), true);
  addEventListener('submit', (event) => {
    if (event.defaultPrevented) return;
    event.preventDefault();
    if (!errors.length) wrong('Sending the form opens the page again and loses what it shows. The code for the form has to call event.preventDefault() first.');
  });

  function fill(field, text) {
    if (ticks(field)) return void (value(field) !== text && field.click());
    if (field.matches('select')) {
      const option = [...field.options].find((one) => words(one.text).toLowerCase() === words(text).toLowerCase());
      if (!option) throw new Error(`"${label(field)}" has no choice "${text}". It has: ${choices(field).join(', ')}.`);
      text = option.value;
    }
    field.value = text;
    for (const kind of ['input', 'change']) field.dispatchEvent(new Event(kind, { bubbles: true }));
  }

  /**
   * Fill in the form and send it. A field with a new name is found by its type, and one that wasn't there before gets anything that fits.
   * exact is for a check that depends on the choice. For the others, any choice will do if the one they know is gone.
   */
  function add({ entry, form: known = [], exact }) {
    const filled = new Map();
    for (const [name, text] of Object.entries(entry)) {
      const field = known.find((one) => one.name === name), same = field && all(FIELDS).filter((one) => type(one) === field.type && !filled.has(one));
      const renamed = same?.length && !same.some((one) => label(one) === name) && same.find((one) => !known.some((other) => other.name === label(one)));
      if (renamed) filled.set(renamed, field.type === 'choice' ? choices(renamed)[field.choices.indexOf(text)] ?? text : text);
      else {
        const found = find(FIELDS, name), other = found.matches('select') && !exact && !choices(found).includes(text);
        filled.set(found, other ? choices(found)[field?.choices?.indexOf(text)] ?? choices(found)[0] ?? text : text);
      }
    }
    const [first] = filled.keys(), fits = { number: '1', date: '2026-01-10', time: '12:00', email: 'someone@example.com', url: 'https://example.com', text: 'Something' };
    for (const field of all(FIELDS)) if (first.form && field.form === first.form && !filled.has(field) && !field.value) filled.set(field, field.min || (fits[type(field)] ?? choices(field)[0]));
    for (const [field, text] of filled) fill(field, text);
    let box = first.form ?? first.parentElement;
    while (box !== document.body && !box.querySelector(SENDS)) box = box.parentElement;
    const button = [...box.querySelectorAll(SENDS)].find(visible);
    if (!button) throw new Error('There is no button that adds an entry.');
    button.click();
  }

  const look = () => [picture(document.body, true), getComputedStyle(document.body).backgroundColor, getComputedStyle(document.body).color, document.body.innerHTML].join('\n');
  const rows = (texts) => picture().split('\n').filter((line) => texts.every((text) => has(line, text))).length;
  /* A game. Keys go to the whole page, the way they do from a keyboard. */
  const CELLS = 'td, th, [role=gridcell], [role=cell], [role=columnheader]';
  const tableRows = () => all('tr, [role=row]').filter((row) => !row.querySelector('tr, [role=row]'));
  const rowText = (row) => [...row.querySelectorAll(CELLS)].filter(visible).map((cell) => picture(cell, true)).join(' | ');
  const key = (kind, name) => document.body.dispatchEvent(new KeyboardEvent(kind, { key: name, code: name === ' ' ? 'Space' : name.length === 1 ? `Key${name.toUpperCase()}` : name, bubbles: true, cancelable: true }));
  const ways = { up: (x, y) => y < -3, down: (x, y) => y > 3, left: (x) => x < -3, right: (x) => x > 3, any: (x, y) => Math.abs(x) + Math.abs(y) > 3, still: (x, y) => Math.abs(x) + Math.abs(y) < 0.01 };
  /** How far a part moves in one picture of the game. A jump back to the middle doesn't count. */
  async function speed(name) {
    let most = 0;
    for (let n = 0, was = part(name); n < 20; n++) {
      await pass(1000 / 60);
      const at = part(name), far = Math.hypot(at.x - was.x, at.y - was.y);
      if (far < 60) most = Math.max(most, far);
      was = at;
    }
    return most;
  }

  const act = {
    add,
    /** Choose a file, the way a person does. Reading it takes a moment that isn't on the page's clock. */
    async load({ text, name = 'payments.csv' }) {
      const field = all(FIELDS).find((one) => one.type === 'file'), files = new DataTransfer();
      if (!field) throw new Error('There is no field for a file.');
      files.items.add(new File([text], name, { type: 'text/csv' }));
      field.files = files.files;
      for (const kind of ['input', 'change']) field.dispatchEvent(new Event(kind, { bubbles: true }));
      await files.files[0].text();
      for (let n = 0; n < 20; n++) await breathe();
    },
    /** The page has to say something, no matter in which words. Only looking different isn't enough, because the payments could be gone. */
    told({ why }) { if (picture() === memo.words && !said.length) throw new Error(`${why}, the page has to say that it can't read it, but it says nothing.`); },
    wait: ({ seconds }) => pass(seconds * 1000),
    drawn({ part: name }) { part(name); },
    /** Some words must not come before all of these parts are gone. */
    last({ parts: names, text }) { const left = names.filter((name) => parts()[name]); if (left.length && has(picture(), text)) throw new Error(`The page shows "${text}" already, but ${left.map((name) => `'${name}'`).join(' and ')} is still there.`); },
    absent({ part: name, why }) { if (parts()[name]) throw new Error(`${why}, the game must not draw '${name}' anymore.`); },
    /** Move the player to a part with the arrow keys, until the page shows some words or the part is gone. flat is for a part that comes by itself, and last for words that have to wait. */
    async chase({ part: name, text, flat, seconds, last }) {
      const held = new Set(), set = (name, down) => { if (down !== held.has(name)) { key(down ? 'keydown' : 'keyup', name); held[down ? 'add' : 'delete'](name); } };
      let there = false;
      for (const end = now + seconds * 1000; now < end && !there; there = text ? has(picture(), text) : !parts()[name]) {
        const to = parts()[name], from = part('player');
        for (const [less, more, gap] of [['ArrowLeft', 'ArrowRight', (to?.x ?? from.x) - from.x], ...(flat ? [] : [['ArrowUp', 'ArrowDown', (to?.y ?? from.y) - from.y]])]) {
          set(less, gap < -4);
          set(more, gap > 4);
        }
        await pass(1000 / 60);
        if (last) act.last(last);
      }
      for (const name of [...held]) set(name, false);
      if (!there) throw new Error(text ? `For ${seconds} seconds, the player went to '${name}', but the page never showed "${text}".` : `For ${seconds} seconds, the player went to '${name}', but it is still there.`);
    },
    /** In the air, another press must not send the player higher than one jump does. */
    async jump() {
      const highest = async (again) => {
        const from = part('player').y;
        let top = 0;
        await act.hold({ key: 'ArrowUp', seconds: 0.05 });
        for (let n = 0; n < 240; n++) {
          if (again && n % 12 === 6) await act.hold({ key: 'ArrowUp', seconds: 0.05 });
          else await pass(1000 / 60);
          top = Math.max(top, from - part('player').y);
        }
        return top;
      };
      const once = await highest(false);
      if (await highest(true) > once * 1.3) throw new Error("When the up arrow key is pressed again in the air, the player jumps again. It has to land first.");
    },
    /** Press a key again and again, until the page shows some words. */
    async tap({ key: name, text, seconds }) {
      for (const end = now + seconds * 1000; now < end;) {
        await act.hold({ key: name, seconds: 0.05 });
        await pass(450);
        if (has(picture(), text)) return;
      }
      throw new Error(`For ${seconds} seconds, '${name === ' ' ? 'the space bar' : name}' was pressed again and again, but the page never showed "${text}".`);
    },
    /** Something turns around at a part. So it was hit, and didn't only fly past it. */
    async turned({ part: name, at, seconds }) {
      let was = part(name), way = 0;
      for (const end = now + seconds * 1000; now < end; ) {
        await pass(1000 / 60);
        const is = part(name), goes = Math.sign(is.x - was.x), far = Math.abs(is.x - was.x);
        if (way && goes && goes !== way && far < 60 && Math.abs(is.x - part(at).x) < 60) return;
        [way, was] = [goes || way, is];
      }
      throw new Error(`In ${seconds} seconds, '${at}' never hits '${name}'.`);
    },
    begin() { (all(BUTTONS).find((one) => /^(start|play|begin|new game)/i.test(title(one))) ?? { click: () => key('keydown', ' ') }).click(); },
    async hold({ key: name, seconds }) {
      key('keydown', name);
      await pass(seconds * 1000);
      key('keyup', name);
    },
    mark() { memo.parts = structuredClone(parts()); },
    moved({ part: name, way, why }) {
      const at = part(name), was = memo.parts[name] ?? at;
      if (!ways[way](at.x - was.x, at.y - was.y)) throw new Error(`${why}, '${name}' ${way === 'still' ? 'must not move, but it does' : way === 'any' ? 'has to move, but it stays where it is' : `has to move ${way}, but it ${ways.still(at.x - was.x, at.y - was.y) ? 'stays where it is' : 'moves another way'}`}.`);
    },
    /** Play along: hold the keys that keep each paddle where the ball is. */
    async play({ seconds, sides }) {
      const held = new Set(), set = (name, down) => { if (down !== held.has(name)) { key(down ? 'keydown' : 'keyup', name); held[down ? 'add' : 'delete'](name); } };
      for (const end = now + seconds * 1000; now < end;) {
        for (const { part: name, up, down } of sides) {
          const gap = part('ball').y - part(name).y;
          set(up, gap < -8);
          set(down, gap > 8);
        }
        await pass(1000 / 60);
      }
      for (const name of [...held]) set(name, false);
    },
    async until({ text, no, seconds }) {
      for (const end = now + seconds * 1000; now < end;) {
        if (has(picture(), text) !== Boolean(no)) return;
        await pass(250);
      }
      throw new Error(`After ${seconds} seconds, the page still ${no ? 'shows' : "doesn't show"} "${text}".`);
    },
    async pace({ part: name }) { memo.speed = await speed(name); },
    async faster({ part: name }) {
      const fast = await speed(name);
      if (fast < memo.speed * 1.05) throw new Error(`After playing for a while, '${name}' has to be faster than at the start. It moved ${memo.speed.toFixed(1)} each time, and now ${fast.toFixed(1)}.`);
    },
    heard({ why }) { if (!sounds) throw new Error(`${why}, there has to be a sound, but there is none.`); },
    /** Every item in the menu has to lead to a part of this page that shows something. */
    menu() {
      const links = all('a[href^="#"]');
      if (!links.length) throw new Error('The page has no menu. A menu item is a link such as <a href="#about">About</a>.');
      for (const link of links) {
        link.click();
        const id = decodeURIComponent(link.hash.slice(1)), target = document.getElementById(id);
        if (!target) throw new Error(`The menu item "${title(link)}" leads nowhere. Nothing on the page has the id "${id}".`);
        if (!visible(target) || !picture(target)) throw new Error(`The menu item "${title(link)}" leads to a part of the page that shows nothing.`);
      }
    },
    part({ name, texts }) {
      const link = all('a[href^="#"]').find((one) => plain(title(one)) === plain(name));
      if (!link) throw new Error(`The menu has no item "${name}". It has: ${all('a[href^="#"]').map(title).join(', ') || 'none'}.`);
      link.click();
      const target = document.getElementById(decodeURIComponent(link.hash.slice(1))), box = target && (picture(target).length > name.length + 2 ? target : target.parentElement);
      const missing = [...(target ? [] : [name]), ...texts].find((text) => !box || !has(picture(box), text));
      if (missing) throw new Error(`The menu item "${name}" has to lead to a part of the page that shows "${missing}".`);
    },
    fits() {
      const over = (node) => node.getBoundingClientRect().right > innerWidth + 1, wide = [...document.body.querySelectorAll('*')].find((node) => visible(node) && over(node) && ![...node.children].some(over));
      if (document.documentElement.scrollWidth > innerWidth + 1) throw new Error(`On a phone, the page is ${document.documentElement.scrollWidth} wide, but the screen only ${innerWidth}.${wide ? ` <${wide.localName}>${words(wide.innerText) ? ` with "${words(wide.innerText).slice(0, 40)}"` : ''} sticks out.` : ''}`);
    },
    described() {
      const pictures = all('img'), name = (one) => words(one.alt), dark = pictures.find((one) => !name(one));
      if (dark) throw new Error('A picture has no description. Write what it shows into alt, such as <img alt="Our shop">.');
      const broken = pictures.find((one) => one.complete && !one.naturalWidth);
      if (broken) throw new Error(`The picture "${name(broken)}" can't be shown, because there is no such file. Leave out src, and the page draws one: <img alt="${name(broken)}">.`);
    },
    pictures({ names }) {
      const shown = all('img, svg, [role=img]').filter((one) => one.getBoundingClientRect().width > 20).map((one) => plain(one.alt ?? one.ariaLabel ?? ''));
      const missing = names.find((name) => !shown.some((one) => one.includes(plain(name))));
      if (missing) throw new Error(`There is no picture with the description "${missing}".`);
    },
    /** Things that belong together, such as a service and its price, have to stand next to each other. In one sentence, each price stands between its own name and the next or last one. */
    pairs({ pairs }) {
      for (const [one, two] of pairs) {
        const box = together([one, two]), at = where(box, one), names = pairs.map(([name]) => name).filter((name) => name !== one && has(box, name)), others = names.map((name) => where(box, name));
        if (!names.length) continue;
        const after = box.slice(at + one.length, Math.min(box.length, ...others.filter((other) => other > at))), before = box.slice(Math.max(0, ...names.map((name) => where(box, name) + name.length).filter((end) => end <= at)), at);
        if (!has(after, two) && !has(before, two)) throw new Error(`"${two}" has to stand next to "${one}", and not next to "${names[0]}".`);
      }
    },
    /** Three bars, of which each is as long or as high as its number says. With ordered, they also stand in this order. */
    bars({ values, ordered }) {
      const painted = (node) => node.matches('rect, progress, meter') || !/^(rgba\(.*, 0\)|transparent)$/.test(getComputedStyle(node).backgroundColor) || getComputedStyle(node).backgroundImage !== 'none';
      const sizes = [...[...document.body.querySelectorAll('*')].filter((node) => visible(node) && painted(node)).map((node) => node.getBoundingClientRect()), ...[...drawings.values()].flatMap((one) => one.boxes)];
      for (const [long, thick, along] of [['width', 'height', 'y'], ['height', 'width', 'x']]) {
        const most = Math.max(...values), found = sizes.filter((size) => size[long] > 2 && size[thick] > 2), near = (one, two) => Math.abs(one - two) < 2;
        for (const top of found) {
          const fits = values.map((value) => found.filter((size) => near(size[thick], top[thick]) && Math.abs(size[long] / top[long] - value / most) < 0.04));
          const last = fits.reduce((at, some) => Math.min(...some.map((size) => size[along]).filter((one) => one > at + 1)), -Infinity);
          if (fits.every(({ length }) => length) && (!ordered || last < Infinity)) return;
        }
      }
      throw new Error(`There are no bars that are as long as these numbers say${ordered ? ', in this order' : ''}: ${values.join(', ')}. The longest one has to be for ${Math.max(...values)}.`);
    },
    /** A line from left to right that is as high at each of its points as the numbers say. Where its scale starts doesn't matter. */
    line({ values }) {
      const get = (node, ...names) => names.map((name) => Number(node.getAttribute(name))), dots = (numbers) => numbers.flatMap((x, n) => (n % 2 ? [] : [{ x, y: numbers[n + 1] }]));
      const drawn = [...document.querySelectorAll('svg')].filter(visible).flatMap((svg) => [
        ...[...svg.querySelectorAll('polyline, polygon')].map((one) => dots((one.getAttribute('points').match(/-?[\d.]+/g) ?? []).map(Number))),
        ...[...svg.querySelectorAll('path')].map((one) => [...(one.getAttribute('d') ?? '').matchAll(/[MLCQ][^A-Za-z]+/g)].flatMap(([part]) => { const all = dots((part.match(/-?[\d.]+/g) ?? []).map(Number)); return /[CQ]/.test(part) ? all.slice(-1) : all; })),
        [...svg.querySelectorAll('circle')].map((one) => { const [x, y] = get(one, 'cx', 'cy'); return { x, y }; }),
        [...svg.querySelectorAll('line')].flatMap((one, n) => { const [x, y, x2, y2] = get(one, 'x1', 'y1', 'x2', 'y2'); return [...(n ? [] : [{ x, y }]), { x: x2, y: y2 }]; }),
      ]);
      // A canvas can also be drawn piece by piece.
      const pieces = [...drawings.values()].flatMap(({ lines }) => [...lines, lines.filter(({ length }) => length === 2).flatMap(([one, two], n) => (n ? [two] : [one, two]))]);
      const high = values.indexOf(Math.max(...values)), low = values.indexOf(Math.min(...values)), range = values[high] - values[low];
      const fits = (some) => { const tall = some[low].y - some[high].y; return tall > 5 && some.every(({ x, y }, n) => (!n || x > some[n - 1].x) && Math.abs(some[low].y - y - ((values[n] - values[low]) / range) * tall) < 0.04 * tall + 1); };
      if (![...drawn, ...pieces].some((points) => points.some((_, n) => n + values.length <= points.length && fits(points.slice(n, n + values.length))))) throw new Error(`There is no line that goes from left to right through these numbers: ${values.join(', ')}.`);
    },
    /** A round chart whose slices are as big as these parts of the whole. */
    pie({ parts: want }) {
      const slices = [...drawings.values()].flatMap((one) => one.slices), close = (all) => want.every((part) => all.some((one) => Math.abs(one - part) < 0.02));
      const round = [...document.querySelectorAll('*')].filter(visible).map((node) => getComputedStyle(node).backgroundImage).filter((image) => image.includes('conic-gradient'));
      const stops = round.map((image) => [0, ...[...image.replace(/(rgba?|hsla?)\([^)]*\)/g, '').matchAll(/([\d.]+)(%|deg|turn|rad)/g)].map(([, size, unit]) => size / { '%': 100, deg: 360, turn: 1, rad: 2 * Math.PI }[unit]), 1]);
      const gaps = stops.map((all) => all.map((one, n) => one - (all[n - 1] ?? 0)));
      const arcs = [...document.querySelectorAll('svg path')].filter(visible).flatMap((one) => {
        const [, x1, y1, size, large, x2, y2] = (one.getAttribute('d').replace(/,/g, ' ').match(/([-\d.e]+) +([-\d.e]+) *A *([\d.e]+) +[\d.e]+ +[-\d.]+ +([01]) +[01] +([-\d.e]+) +([-\d.e]+)/) ?? []).map(Number);
        const half = 2 * Math.asin(Math.min(1, Math.hypot(x2 - x1, y2 - y1) / 2 / size)) / (2 * Math.PI);
        return size ? [large ? 1 - half : half] : [];
      });
      const rings = [...document.querySelectorAll('svg circle[stroke-dasharray]')].filter(visible).map((one) => { const [on, off] = one.getAttribute('stroke-dasharray').split(/[ ,]+/).map(Number), all = Number(one.getAttribute('pathLength')) || 2 * Math.PI * one.r.baseVal.value; return on / (Math.abs(on + off - all) < 1 ? on + off : all); });
      if (![slices, arcs, rings, ...gaps].some(close)) throw new Error(`There is no round chart with slices of these sizes: ${want.map((part) => `${Math.round(part * 100)}%`).join(', ')}.`);
    },
    /** What the rows of a table say. row has to be together in one row, no must not, order is from top to bottom, and count says how many rows have one of these. */
    table({ row, no, order, either, count, of }) {
      const all = tableRows().map(rowText).filter(Boolean), at = (texts) => all.findIndex((text) => texts.every((part) => has(text, part)));
      if (!all.length) throw new Error('The page has no table. Show it with a <table>.');
      const shows = `The table shows: ${all.map(words).slice(0, 8).join(' / ')}`;
      if (row && at(row) < 0) throw new Error(`No row of the table shows ${row.join(' and ')}. ${shows}`);
      if (no && at(no) >= 0) throw new Error(`A row of the table still shows ${no.join(' and ')}. ${shows}`);
      if (of && all.filter((text) => of.some((part) => has(text, part))).length !== count) throw new Error(`The table has to show ${count} of the entries. ${shows}`);
      if (order) {
        const now = order.map((part) => at([part])), up = now.every((one, n) => one >= 0 && (!n || one > now[n - 1])), down = now.every((one, n) => one >= 0 && (!n || one < now[n - 1]));
        if (!up && !(either && down)) throw new Error(`The rows of the table have to stand in this order: ${order.join(', ')}. ${shows}`);
      }
    },
    /** A click on the title of a column. */
    head({ column }) {
      const found = all('th, [role=columnheader]').filter((one) => has(picture(one), column)).at(-1) ?? tableRows()[0]?.querySelectorAll('td').values().find((one) => has(picture(one), column));
      if (!found) throw new Error(`The table has no column "${column}".`);
      let title = found;
      for (let part; (part = [...title.children].find((child) => visible(child) && has(picture(child), column))); ) title = part;
      title.click();
    },
    /** Change what a table says, the way a person does: click on it, type, and press Enter. */
    async edit({ row, text }) {
      const cell = () => {
        const line = tableRows().find((one) => row.every((part) => has(rowText(one), part)));
        return [...line?.querySelectorAll('td, [role=gridcell]') ?? []].find((one) => has(picture(one, true), row[0]));
      };
      const fields = () => [...document.querySelectorAll('td, [role=gridcell]')].flatMap((one) => [...one.querySelectorAll(FIELDS)]).filter(visible), before = cell()?.querySelector(FIELDS);
      if (!cell()) throw new Error(`No row of the table shows ${row.join(' and ')}.`);
      const open = () => before ?? cell()?.querySelector(FIELDS) ?? fields()[0] ?? [document.activeElement, cell()].find((one) => one?.isContentEditable);
      const ways = [() => { for (const name of ['mousedown', 'mouseup']) cell().dispatchEvent(new MouseEvent(name, { bubbles: true })); cell().click(); }, () => cell()?.focus(), () => cell()?.dispatchEvent(new MouseEvent('dblclick', { bubbles: true }))];
      for (const way of ways) if (!open()) { way(); await pass(50); }
      const field = open();
      if (!field) throw new Error(`After a click on ${row[0]} in the table, there is nothing to type into.`);
      field.focus();
      if (field.isContentEditable) { field.textContent = text; field.dispatchEvent(new Event('input', { bubbles: true })); } else fill(field, text);
      if (field.isConnected) field.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', code: 'Enter', keyCode: 13, bubbles: true }));
      if (field.isConnected) { field.blur(); field.dispatchEvent(new Event('blur')); }
    },
    type: ({ into, text, near }) => fill(find(FIELDS, into, near), text),
    click: ({ on, near }) => find(BUTTONS, on, near).click(),
    /** Click a button that has to have this name. A click that someone really did can also mean a button with a shorter one. */
    press({ on, near }) {
      const button = find(BUTTONS, on, near);
      if (!plain(title(button)).includes(plain(on))) throw new Error(`There is no button "${on}". The page has: ${[...new Set(all(BUTTONS).map(title).filter(Boolean))].slice(0, 12).join(', ')}.`);
      button.click();
    },
    /** Use the button that deletes an entry. It is the closest one to these words, and it can also be a picture. */
    remove({ text }) {
      const near = all(BUTTONS).filter((button) => !button.form?.querySelector(FIELDS)).map((button) => [away(button, text), button]), least = Math.min(...near.map(([up]) => up));
      const row = near.filter(([up]) => up === least && up < Infinity).map(([, button]) => button);
      const button = row.find((one) => [title(one), one.ariaLabel, one.title].some((name) => /delete|remove|trash|^\W*x\W*$|[×✕✖❌🗑]/iu.test(name ?? ''))) ?? (row.length === 1 && row[0]);
      if (!button) throw new Error(`There is no button to delete "${text}".`);
      button.click();
    },
    /** Like type, but the field has to have this name. */
    enter({ into, text }) {
      const field = find(FIELDS, into);
      if (!plain(label(field)).includes(plain(into))) throw new Error(`There is no field "${into}". The page has: ${[...new Set(all(FIELDS).map(label))].join(', ')}.`);
      fill(field, text);
    },
    see({ text, what, other = text }) { if (![text, other].some((one) => has([picture(), ...said].join('\n'), one))) throw new Error(`The page doesn't show ${what ? `${what}, ` : ''}"${text}".${lost(text)}`); },
    /** A number or a name that the page works out. It has to be in the same line as the words for it, or in the next one if they stand alone. */
    beside({ label: name, texts, after }) {
      const all = [...lines(), ...said], near = name ? all.filter((line, n) => has(line, name) || (n && plain(all[n - 1]) === plain(name))) : all;
      if (!near.length) throw new Error(`The page doesn't show "${name}"${after ? ` ${after}` : ''}.${lost(name)}`);
      if (!near.some((line) => texts.some((text) => has(line, text)))) throw new Error(name ? `Next to "${name}", the page has to show "${texts[0]}"${after ? ` ${after}` : ''}. It shows "${near[0]}".${lost(texts[0])}` : `The page doesn't show "${texts[0]}"${after ? ` ${after}` : ''}.`);
    },
    /** Every entry says which day of the week its date is. Its row is all around its name that shows no other entry. */
    weekday({ near, others, text }) {
      const shows = (box, one) => has(picture(box), one), names = [...document.body.querySelectorAll('*')].filter((node) => visible(node) && shows(node, near) && ![...node.children].some((child) => shows(child, near)));
      const around = names.map((node) => { while (node.parentElement !== document.body && !others.some((other) => shows(node.parentElement, other))) node = node.parentElement; return picture(node); });
      if (!around.length) throw new Error(`The page doesn't show "${near}".`);
      if (!around.some((row) => new RegExp(`\\b${text.slice(0, 3)}(${text.slice(3)})?\\b`, 'i').test(row))) throw new Error(`The entry "${near}" has to show ${text}, the day of the week of its date. It shows "${words(around[0])}".`);
    },
    gone({ text, what }) { if (has(picture(), text)) throw new Error(`The page still shows ${what ? `${what}, ` : ''}"${text}".`); },
    /** What a field says now, such as the box for done in the row of a task. */
    value({ of, near, text }) {
      const now = value(find(FIELDS, of, near));
      if (now !== text) throw new Error(`${of}${near ? ` at ${near}` : ''} is "${now}". It has to be "${text}".`);
    },
    order({ texts }) {
      const list = together(texts), now = [...texts].sort((a, b) => where(list, a) - where(list, b));
      if (now.join() !== texts.join()) throw new Error(`The order is ${now.join(', ')}. It has to be ${texts.join(', ')}.`);
    },
    only({ texts, gone, why }) { if (has(together(texts), gone)) throw new Error(why ? `${why}. It still shows "${gone}".` : `"${gone}" was deleted, but the list still shows it.`); },
    list({ texts, text }) { if (!has(together(texts), text)) throw new Error(`The list doesn't show "${text}".`); },
    remember() { memo.stood = standing(); },
    stays() {
      const now = standing(), gone = memo.stood.find(([name, text]) => !now.some(([other, one]) => other === name && has(one, text)));
      if (gone) throw new Error(`Before this change, the page had ${gone[0]} "${gone[1]}". It is gone now, and nobody asked for that. Put it back.`);
    },
    blank() { memo.blank = lines(); },
    /** After every entry was deleted. A message may still say what was. Anything else that is new says something about entries that are gone. */
    empty({ texts, names = [] }) {
      const shown = picture().split('\n').filter((line) => !/\b(deleted|removed)\b/i.test(line)).join('\n'), left = texts.find((text) => has(shown, text));
      if (left) throw new Error(`Every entry was deleted, but the page still shows "${left}". It has to show the list and the totals again, also when nothing is left.`);
      const stale = memo.blank && lines().find((line) => !memo.blank.includes(line) && !/\b(deleted|removed)\b/i.test(line) && (/[1-9]/.test(line) || names.some((name) => has(line, name))));
      if (stale) throw new Error(`Every entry was deleted, but the page still shows "${stale}". Before the first entry, it didn't. Show everything again after every change, also when nothing is left.`);
    },
    /** How some words look. Anything around them counts too, because a line through a whole row goes through its words. */
    look({ text, style, has: want, no }) {
      let box = document.body;
      for (let part; (part = [...box.children].find((child) => visible(child) && has(picture(child), text))); ) box = part;
      if (!has(picture(box), text)) throw new Error(`The page doesn't show "${text}".`);
      let found = false;
      for (; box; box = box.parentElement) found ||= getComputedStyle(box)[style].includes(want);
      if (found === Boolean(no)) throw new Error(`"${text}" ${no ? 'must not have' : 'has to have'} the style ${want}.`);
    },
    /** Try to add a wrong entry. The list has to stay the same, and the page has to say something. */
    async refuse({ texts, ...one }) {
      const list = together(texts), lines = picture().split('\n');
      said.length = 0;
      add(one);
      await pass(50);
      if (together(texts) !== list) throw new Error('The page added the wrong entry to the list.');
      if (!said.length && picture().split('\n').every((line) => line.length < 5 || lines.includes(line))) throw new Error("The page did not add the wrong entry, but it doesn't say why.");
    },
    /** Remember how the page looks now, how often it shows an entry, and whether it shows some words. The steps after this one compare that. */
    /** A button can be for what is ticked, or for what is not. So one entry is, if the list has boxes for that. */
    tick({ near }) {
      const boxes = all('input[type=checkbox]').map((box) => [away(box, near), box]), least = Math.min(...boxes.map(([up]) => up));
      if (boxes.length > 1 && least < Infinity) boxes.find(([up]) => up === least)[1].click();
    },
    notice({ texts = [], text }) { Object.assign(memo, { look: look(), words: picture(), rows: rows(texts), shown: Boolean(text) && has(picture(), text) }); },
    changed({ on }) { if (look() === memo.look) throw new Error(`Nothing on the page changes after a click on "${on}". Its onclick has to run the function that does it.`); },
    more({ texts, on }) {
      if (memo.rows ? rows(texts) <= memo.rows : look() === memo.look) throw new Error(`After a click on "${on}", the page doesn't show "${texts[0]}" once more.`);
    },
    /** Words that are gone when the page is opened again were only a message. Any others say something about the entries, so they have to be right after every change. */
    lasting({ text }) { memo.lasts = has(picture(), text); },
    steady({ text }) {
      if (memo.lasts && memo.shown !== has(picture(), text)) throw new Error(`After deleting an entry, the page ${memo.shown ? 'still shows' : "doesn't show"} "${text}", but it ${memo.shown ? "doesn't" : 'does'} when the page is opened again. Work it out again every time something changes, also when it has to disappear.`);
    },
    same({ texts }) { if (together(texts) !== listBefore) throw new Error('After closing the page and opening it again, the list is not the same.'); },
  };

  /** Take every step. Opening the page again ends this frame, and the next one goes on from there. */
  async function run() {
    await drawn;  // Until the browser draws the page, nothing on it has a place or a size.
    await pass(50);
    for (let n = from; n < steps.length; n++) {
      const { do: what, maybe, ...step } = steps[n], again = (next) => tell({ next: { from: n + 1, saved: Object.fromEntries(saved), now, other, memo, ...next }, errors });
      if (what === 'reload') return again({ list: step.texts && together(step.texts) });
      if (what === 'update') return again({ updated: true });
      if (what === 'restart') return tell({ next: { from: n + 1, saved: {}, other: true }, errors });
      onpagehide = () => again();  // The page opens itself again. Nobody minds, as long as everything is still there.
      try {
        await act[what](step);
      } catch (error) {
        if (!maybe) throw error;
        while (n + 1 < steps.length && steps[n + 1].do !== 'restart') n++;  // This page can't do that, so nothing after it can be checked either.
      }
      await pass(50);
    }
    tell({ ...seen(), errors });
  }
  const seen = () => ({ screen: [picture(document.body, true), ...said.map((text) => `Message: ${text}`)].join('\n'), ...(!steps.length && { form: form(), parts: Object.keys(parts()) }) });
  addEventListener('load', () => run().catch(({ message }) => tell({ ...seen(), problem: other ? `With other entries: ${message}` : message, errors })));
}
