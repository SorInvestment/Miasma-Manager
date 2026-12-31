// A small Python editor: colored code drawn behind a normal text box, with line numbers.
const PARTS = /(#.*)|("(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')|\b(and|break|class|continue|def|elif|else|except|False|for|from|if|import|in|is|not|None|or|pass|return|True|try|while|with)\b|\b(\d+)\b|(\w+)(?=\()/g;
const KINDS = ['note', 'text', 'word', 'number', 'name'];

/** Split code into [kind, text] pairs. Joining the text always gives the code back. */
export function color(code) {
  const out = [];
  let from = 0;
  for (const match of code.matchAll(PARTS)) {
    if (match.index > from) out.push(['', code.slice(from, match.index)]);
    out.push([KINDS[match.slice(1).findIndex((part) => part !== undefined)], match[0]]);
    from = match.index + match[0].length;
  }
  if (from < code.length) out.push(['', code.slice(from)]);
  return out;
}

/** Spaces to add after Enter: keep the line's indent, plus one level after a colon. */
export function indent(line) {
  return line.match(/^ */)[0] + (/:\s*(#.*)?$/.test(line) ? '    ' : '');
}

export function makeEditor(box, changed) {
  const text = box.querySelector('textarea'), back = box.querySelector('code'), numbers = box.querySelector('.numbers');
  const draw = () => {
    back.replaceChildren(...color(text.value).map(([kind, part]) => Object.assign(document.createElement('span'), { className: kind, textContent: part })), '\n');
    numbers.textContent = text.value.split('\n').map((_, i) => i + 1).join('\n');
  };
  // Typing through the browser keeps Ctrl+Z working.
  const type = (added) => document.execCommand('insertText', false, added);
  text.oninput = () => {
    draw();
    changed(text.value);
  };
  text.onkeydown = (event) => {
    if (text.readOnly) return;
    if (event.key === 'Tab' && !event.shiftKey) type('    ');
    else if (event.key === 'Enter' && !event.isComposing) type('\n' + indent(text.value.slice(0, text.selectionStart).split('\n').pop()));
    else return;
    event.preventDefault();
  };
  return {
    get value() { return text.value; },
    load(code) {
      text.value = code;
      text.setSelectionRange(0, 0);
      box.scrollTo(0, 0);
      draw();
    },
    lock(locked) {
      text.readOnly = locked;
    },
    replace(code) {
      text.focus();
      text.select();
      type(code);
    },
  };
}
