"""Reads JavaScript and CSS well enough to tell the parts of a file apart. Nothing is run."""
import re

WORD = r"[A-Za-z_$][\w$]*"
# After one of these, a slash starts a pattern such as /\d+/. After anything else, it divides.
BEFORE_PATTERN = re.compile(r"(?:^|[(,=:\[!&|?{};+\-*%~^<>]|\b(?:return|typeof|case|in|of|delete|void|throw|new|else|do))$")
GOES_ON = re.compile(r"[.,?:+\-*/%&|^=<>)\]}(\[]|(?:else|catch|finally|instanceof|in)\b")  # A line that starts like this belongs to the one above.
NOT_DONE = re.compile(r"(?:[,?:+\-*/%&|^=<(\[{!~.]|=>|\b(?:else|return|new|typeof|extends))$")  # And one that ends like this to the one below.
DEFINED = re.compile(rf"(?:export\s+(?:default\s+)?)?(?:async\s+)?(?:function\s*\*?|class)\s*({WORD})")
DECLARED = re.compile(r"(?:export\s+)?(?:const|let|var)\s+(.*)", re.DOTALL)
HANDLER = re.compile(r"(.+?)\.(?:on([a-z]+)\s*=(?!=)|addEventListener\(\s*['\"`](\w+)['\"`])", re.DOTALL)
DEFINES = re.compile(rf"\b(?:function\s*\*?|class|const|let|var)\s+({WORD})")
TAKES = re.compile(rf"\bfunction\b[^(]*\(([^()]*)\)|\(([^()]*)\)\s*=>|({WORD})\s*=>")  # What a function is given.
FUNCTION = re.compile(rf"=\s*(?:async\s*)?(?:function\b|\([^()]*(?:\([^()]*\)[^()]*)*\)\s*=>|{WORD}\s*=>)")


def blank(code: str) -> str | None:
    """The same code, with spaces for comments and quotes for texts, so only real brackets and names are left. None if something never ends."""
    out, place = [], 0
    while place < len(code):
        two, letter = code[place:place + 2], code[place]
        if two in ("//", "/*"):
            end = code.find("\n", place) if two == "//" else code.find("*/", place + 2)
            if end < 0 and two == "/*":
                return None
            end = len(code) if end < 0 else end + 2 * (two == "/*")
            out.append(re.sub(r"[^\n]", " ", code[place:end]))
        elif letter in "'\"`" or letter == "/" and BEFORE_PATTERN.search("".join(out[-40:]).rstrip()):
            end = text_end(code, place)
            if end is None:
                return None
            out.append('"' * (end - place))
        else:
            end = place + 1
            out.append(letter)
        place = end
    return "".join(out)


def living(code: str) -> str:
    """Like blank, but with the code that a text has inside ${ and }."""
    out, place = list(blank(code)), 0
    while place < len(code):
        if out[place] != '"':
            place += 1
            continue
        end, inner = text_end(code, place), place + 1
        while code[place] == "`" and inner < end - 1:
            if code.startswith("${", inner):
                stop = bracket_end(code, inner + 1)
                out[inner + 2:stop - 1] = living(code[inner + 2:stop - 1])
                inner = stop
            else:
                inner += 1 + (code[inner] == "\\")
        place = end
    return "".join(out)


def text_end(code: str, place: int) -> int | None:
    """Where a text or a pattern ends that starts here."""
    quote, place, group = code[place], place + 1, False
    while place < len(code):
        letter = code[place]
        if letter == "\\":
            place += 1
        elif quote == "`" and code.startswith("${", place):
            place = bracket_end(code, place + 1)
            if place is None:
                return None
            continue
        elif letter == "\n" and quote != "`":
            return None
        elif quote == "/" and letter in "[]":
            group = letter == "["
        elif letter == quote and not group:
            return place + 1
        place += 1
    return None


def bracket_end(code: str, place: int) -> int | None:
    """Where the code ends that a text has inside ${ and }."""
    depth = 0
    while place < len(code):
        letter = code[place]
        if letter in "'\"`":
            place = text_end(code, place)
            if place is None:
                return None
            continue
        depth += (letter == "{") - (letter == "}")
        place += 1
        if not depth:
            return place
    return None


def split(code: str) -> list[str] | None:
    """The statements of a file, each with the comments and blank lines above it. None if its brackets don't match."""
    plain = blank(code)
    if plain is None:
        return None
    found, start, opened = [], 0, []
    for place, letter in enumerate(plain):
        if letter in "([{":
            opened.append(")]}"["([{".index(letter)])
        elif letter in ")]}" and (not opened or opened.pop() != letter):
            return None
        if opened or letter not in ";}\n":
            continue
        done, following = plain[start:place + 1].strip(), plain[place + 1:].lstrip()
        if not done or done == ";":
            continue
        block = letter == "}" and DEFINED.match(done)
        line_ends = letter == "\n" and not NOT_DONE.search(done) and not GOES_ON.match(following)
        if letter == ";" or block or line_ends:
            # A comment behind a statement still belongs to it.
            line = code.find("\n", place)
            rest = plain[place + 1:line if line >= 0 else None]
            end = place + 1 if rest.strip() else place + 1 + len(rest)
            if end > start:
                found.append(code[start:end].strip("\n") if not found else code[start:end].removeprefix("\n"))
                start = end
    if opened:
        return None
    if code[start:].strip():
        found.append(code[start:].removeprefix("\n").rstrip("\n"))
    return found


def names(statement: str) -> list[str]:
    """What a statement defines: a function, values, what happens on a click, or else only itself."""
    plain = blank(statement)
    skipped = len(plain) - len(plain.lstrip())
    plain, text = plain.strip(), statement[skipped:].strip()
    if found := DEFINED.match(plain):
        return [found[1]]
    if found := DECLARED.match(plain):
        return re.findall(WORD, declared(found[1])) or [text]
    if found := HANDLER.match(text):
        # find('form'), document.getElementById('form'), and form are the same thing on a page.
        target = re.findall(r"['\"`]#?([\w-]+)['\"`]", found[1])
        return [f"{target[-1] if target else found[1].strip()}.on{found[2] or found[3]}"]
    return [content(text).rstrip("; ")]


def declared(text: str) -> str:
    """Only the names in: a = f(1), b = 2"""
    kept, depth, value = "", 0, False
    for letter in text:
        if value:
            depth += (letter in "([{") - (letter in ")]}")
            if letter in ",;" and not depth:
                value = False
                kept += " "
        elif letter == "=":
            value = True
        else:
            kept += letter
    return kept


def rules(code: str) -> list[str] | None:
    """The rules of a CSS file, each with what stands above it."""
    plain = re.sub(r"/\*.*?\*/|\"[^\"\n]*\"|'[^'\n]*'", lambda found: re.sub(r"[^\n]", " ", found[0]), code, flags=re.DOTALL)
    found, start, depth = [], 0, 0
    for place, letter in enumerate(plain):
        depth += (letter == "{") - (letter == "}")
        if depth < 0:
            return None
        if not depth and letter in "};":
            found.append(code[start:place + 1].removeprefix("\n"))
            start = place + 1
    if depth:
        return None
    return found + [code[start:].strip("\n")] * bool(code[start:].strip())


def selector(rule: str) -> list[str]:
    plain = re.sub(r"/\*.*?\*/", "", rule, flags=re.DOTALL)
    return [" ".join(plain.partition("{")[0].split())]


def definitions(code: str) -> dict[str, tuple[str, int]] | None:
    """Every function with its content and first line, like the one for Python. None if the code can't be read."""
    parts = split(code)
    if parts is None:
        return None
    found, place = {}, 0
    for part in parts:
        place = code.index(part, place)
        if is_function(part):
            first = len(part) - len(blank(part).lstrip())
            found[names(part)[0]] = (content(part), code.count("\n", 0, place + first) + 1)
        place += len(part)
    return found


def never_used(files: dict[str, str]) -> list[str]:
    """Functions of a page that nothing else mentions, so they never run."""
    code, everything = files.get("script.js", ""), "\n".join(files.values())
    return [name for name in definitions(code) or {} if name.isidentifier() and len(re.findall(rf"(?<![\w$]){name}(?![\w$])", everything)) == 1]


def never_works(code: str) -> list[str]:
    """Constants that get a new value somewhere, which always fails. Left out if the same name can also mean something else there."""
    plain, found = blank(code), []
    for part in split(code) or []:
        for name in names(part) if re.match(r"\s*const\b", blank(part)) else []:
            if name.isidentifier() and DEFINES.findall(plain).count(name) == 1 and not any(re.search(rf"(?<![\w$]){name}(?![\w$])", "".join(one)) for one in TAKES.findall(plain)):
                found += [name] * bool(re.search(rf"(?:^|[\n{{;)>])\s*{name}\s*=(?![=>])", plain))
    return found


def shorthand(before: str) -> bool:
    """Whether a name stands alone in an object, as in { total }. There, it is also the name of a part."""
    depth = 0
    for letter in reversed(before):
        depth += (letter in ")]}") - (letter in "([{")
        if depth < 0:
            return letter == "{" and before.rstrip()[-1] in "{,"
    return False


def own_names(code: str) -> str:
    """Give a value another name if it hides the function that it comes from, as in const total = total(entries). That line always fails.

    Small models write it often, and repeat it in every fix, because the error is about the order of the code. What is called stays the function.
    """
    functions = definitions(code)
    if not functions:
        return code
    for name in filter(str.isidentifier, functions):
        for found in reversed(list(re.finditer(rf"\b(?:const|let|var)\s+({re.escape(name)})\s*=(?!=)", blank(code)))):
            plain, depth, end = blank(code), 0, found.end()
            while end < len(plain) and depth >= 0:
                depth += (plain[end] in "([{") - (plain[end] in ")]}")
                end += 1
            block = living(code)[found.start(1):end]
            uses = [use for use in re.finditer(rf"(?<![\w$.]){re.escape(name)}(?![\w$])(?!\s*\()", block) if not (re.match(r"\s*:", block[use.end():]) and re.search(r"[{,]\s*$", block[:use.start()]))]
            called, short = re.search(rf"(?<![\w$.]){re.escape(name)}\s*\(", block), any(shorthand(block[:use.start()]) for use in uses)
            if depth >= 0 or not called or short or FUNCTION.match(plain[found.end() - 1:]):
                continue
            new = next(one for one in (f"{name}Value", *(f"{name}Value{number}" for number in range(2, 99))) if one not in code)
            for use in reversed(uses):
                code = code[:found.start(1) + use.start()] + new + code[found.start(1) + use.end():]
    return code


def is_function(statement: str) -> bool:
    plain = blank(statement).strip()
    return bool(DEFINED.match(plain) or DECLARED.match(plain) and FUNCTION.search(plain.partition("\n")[0]) or HANDLER.match(statement.strip()) and re.search(r"=>|\bfunction\b", plain))


def content(code: str) -> str:
    """Code without its comments and spacing, to see whether it really changed."""
    plain = blank(code)
    if plain is None:
        return code
    kept = "".join(letter if other != " " else " " for letter, other in zip(code, plain))
    return " ".join(kept.split())


def outside(code: str) -> str:
    """The part of a file that is not inside any function."""
    return "\n".join(content(part) for part in split(code) or [] if not is_function(part))


def keep_rest(old: str, new: str, style: bool = False) -> tuple[str, list[str]]:
    """Put back what a reply left out of a file, and say which parts those were.

    New parts go where the reply has them, because a value has to stand above the first line that uses it. A new line that runs at once goes to
    the end, or above the next one that the reply has too.
    """
    cut, name = (rules, selector) if style else (split, names)
    before, after = cut(old), cut(new)
    if not before or not after:
        return new, []
    old_names, parts = [name(part) for part in before], {}
    for part in after:  # If a reply has the same function twice, the last one counts.
        parts[", ".join(name(part))] = part
    sent, mine = {one for key in map(name, after) for one in key}, {one for key in old_names for one in key}
    if not style and any(runs_at_once(part) and mine & set(DEFINES.findall(blank(part))) for part in after):
        return new, []  # The reply has all of it inside one big block, so putting parts back would run them twice.
    left_out = [key for key in old_names if not sent & set(key)]
    if not left_out:
        return new, []
    merged = [(", ".join(key), text) for key, text in zip(old_names, before) if not sent & set(key) or ", ".join(key) in parts]
    known = {key for key, _ in merged}
    last, held, run = None, [], []
    for key, text in parts.items():
        if key in known:
            where = next(place for place, (one, _) in enumerate(merged) if one == key)
            above = merged[where][1][:len(merged[where][1]) - len(merged[where][1].lstrip("\n"))]
            merged[where] = (key, above + text.lstrip("\n"))
            # The same rule can stand in a style twice. The new one replaces both.
            merged = [pair for place, pair in enumerate(merged) if pair[0] != key or place <= where]
            if style or runs_at_once(text):
                held, run = held + run, []
            merged[where:where] = held
            last, held = where + len(held), []
        elif not style and runs_at_once(text):
            run.append((key, text))
        elif last is None:
            held.append((key, text))
        else:
            last += 1
            merged.insert(last, (key, text))
    first = len(merged) if style else next((place for place, (_, text) in enumerate(merged) if runs_at_once(text)), len(merged))
    merged[first:first] = held
    merged += run
    return "\n".join(text for _, text in merged).strip("\n") + "\n", [", ".join(key) for key in left_out]


def runs_at_once(statement: str) -> bool:
    plain = blank(statement).strip()
    return not (DEFINED.match(plain) or DECLARED.match(plain))
