// Uses a page the way a person does. The page is locked into a frame, where it can't load, send, or save anything itself.

/** What a locked page may use: its own code, styles, and pictures. The page around it also needs a rule against other addresses in its frames. */
const RULES = "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: blob:; media-src data: blob:; font-src data:; form-action 'none'; base-uri 'none'";
const BEGAN = Date.UTC(2026, 0, 15, 15);  // Every use starts at the same moment, so its result never depends on the day.

/** Get the work from the engine, and report every result as soon as it is there. */
export async function work() {
  const { uses, limit } = await (await fetch('work')).json();
  for (const one of uses) await fetch('result', { method: 'POST', body: JSON.stringify(await use(one, limit)) });
  document.querySelector('p').textContent = 'Finished. You can close this page.';
  close();
}

/** Do the steps in order, up to the first problem. Opening the page again gives it a new frame, but keeps what it saved. */
export async function use({ page, steps }, limit) {
  const late = performance.now() + limit * 1000, errors = [];
  for (let start = { steps, from: 0, saved: {}, now: BEGAN }; ;) {
    const report = await visit(page, start, late - performance.now());
    errors.push(...report.errors ?? []);
    if (!report.next) return { problem: null, screen: '', ...report, errors };
    start = { steps, from: report.next, saved: report.saved, now: report.now };
  }
}

function visit(page, start, left) {
  return new Promise((finish) => {
    const secret = crypto.randomUUID(), frame = document.createElement('iframe');  // A page that doesn't know the secret can't report a result itself.
    const end = (report) => {
      clearTimeout(late);
      removeEventListener('message', hear);
      removeEventListener('securitypolicyviolation', leave);
      frame.remove();
      finish(report);
    };
    const hear = ({ source, data: { secret: told, ...report } }) => { if (source === frame.contentWindow && told === secret) end(report); };
    const leave = ({ effectiveDirective: rule }) => { if (rule === 'frame-src') end({ problem: 'The page tried to open another address. A project has to stay on its own page.' }); };
    const late = setTimeout(() => end({ problem: 'It was still busy when its time was up, so it was stopped. Look for a loop that never ends.', stopped: true }), left);
    addEventListener('message', hear);
    addEventListener('securitypolicyviolation', leave);
    frame.setAttribute('sandbox', 'allow-scripts allow-forms');
    frame.style.cssText = 'position: fixed; left: 0; top: 4em; width: 1000px; height: 700px; border: 0; background: white';
    const given = JSON.stringify({ ...start, secret }).replaceAll('<', '\\u003c');
    frame.srcdoc = `<!DOCTYPE html><meta http-equiv="Content-Security-Policy" content="${RULES}"><script>(${inside})(${given})</script>${page}`;
    document.body.append(frame);
  });
}

/** Runs inside the frame, before any code of the page. It goes there as text, so it can't use anything from outside. */
function inside({ steps, from, saved: kept, now: began, secret }) {
  document.currentScript.remove();  // The page must not find out what will be checked.
  const outer = parent, errors = [];
  const tell = (report) => outer.postMessage({ secret, errors, ...report }, '*');
  addEventListener('error', ({ message }) => errors.push(message));
  addEventListener('unhandledrejection', ({ reason }) => errors.push(String(reason?.message ?? reason)));

  // A locked page has no storage. This one works the same way.
  const saved = new Map(Object.entries(kept)), methods = {
    getItem: (key) => saved.get(`${key}`) ?? null, setItem: (key, value) => void saved.set(`${key}`, `${value}`), removeItem: (key) => void saved.delete(`${key}`),
    clear: () => saved.clear(), key: (n) => [...saved.keys()][n] ?? null,
  };
  const storage = new Proxy(methods, {
    get: (_, key) => (key === 'length' ? saved.size : methods[key] ?? saved.get(key)), set: (_, key, value) => (saved.set(key, `${value}`), true),
    has: (_, key) => key in methods || saved.has(key), deleteProperty: (_, key) => (saved.delete(key), true), ownKeys: () => [...saved.keys()],
    getOwnPropertyDescriptor: (_, key) => (saved.has(key) ? { value: saved.get(key), writable: true, enumerable: true, configurable: true } : undefined),
  });
  Object.defineProperty(window, 'localStorage', { value: storage });

  // Time passes only while a step waits. So 20 seconds take a moment, and a slow computer gets the same result as a fast one.
  let now = began, last = 0, drawings = new Map();
  const timers = new Map(), drawn = new Promise(requestAnimationFrame), { port1, port2 } = new MessageChannel();
  const timer = (again) => (run, wait, ...values) => {
    const gap = Math.max(Number(wait) || 0, again ? 4 : 1);  // Browsers have shortest times like these too.
    timers.set(++last, { at: now + gap, gap, again, run: () => run(...values) });
    return last;
  };
  const forget = (id) => void timers.delete(id);
  Object.assign(window, {
    setTimeout: timer(false), setInterval: timer(true), clearTimeout: forget, clearInterval: forget,
    requestAnimationFrame: (draw) => (drawings.set(++last, draw), last), cancelAnimationFrame: (id) => void drawings.delete(id),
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
      const due = drawings;
      drawings = new Map();
      for (const draw of due.values()) safely(draw, now - began);
      await breathe();
    }
  }

  // A person goes by the words on the page, so a step does too.
  const words = (text) => (text ?? '').replace(/\s+/g, ' ').trim();
  const called = (node) => words(node.labels?.[0]?.innerText || node.ariaLabel || node.placeholder || node.innerText || node.value || node.title);
  function find(kind, name) {
    const nodes = [...document.querySelectorAll(kind)].filter((node) => node.checkVisibility({ visibilityProperty: true }));
    const node = nodes.find((one) => called(one).toLowerCase() === name.toLowerCase());
    if (!node) throw new Error(`"${name}" is not on the page. It has: ${nodes.map(called).join(', ') || 'nothing of this kind'}.`);
    return node;
  }
  const act = {
    type({ into, text }) {
      const field = find('input, select, textarea', into);
      field.value = text;
      for (const kind of ['input', 'change']) field.dispatchEvent(new Event(kind, { bubbles: true }));
    },
    click: ({ on }) => find('button, a, input[type=button], input[type=submit]', on).click(),
    wait: ({ seconds }) => pass(seconds * 1000),
    see({ text }) { if (!words(document.body.innerText).includes(text)) throw new Error(`The page doesn't show "${text}".`); },
  };

  addEventListener('load', async () => {
    await drawn;  // Until the browser draws the page, nothing on it has a place or a size.
    let problem = null;
    try {
      await pass(50);
      for (let n = from; n < steps.length; n++) {
        if (steps[n].do === 'reload') return tell({ next: n + 1, saved: Object.fromEntries(saved), now });
        await act[steps[n].do](steps[n]);
        await pass(50);
      }
    } catch (error) { problem = error.message; }
    tell({ problem, screen: document.body.innerText });
  });
}
