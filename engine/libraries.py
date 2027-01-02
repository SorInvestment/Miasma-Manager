"""Code that others have written, for pages that need charts, tables, a database, or a game. All of it is stored here, and nothing is ever downloaded.

A page asks for one with a line in index.html, such as <script src="chart.js"></script>. Before the page is opened, the whole library takes the place of that line.
"""
import hashlib
import re
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

from .project import Refused

FOLDER = Path(__file__).with_name("libraries")


@dataclass(frozen=True)
class Library:
    name: str
    title: str
    version: str
    license: str
    source: str  # The npm package and the file in it, which is the same down to the last letter.
    files: dict[str, str]  # Each with its fingerprint. If a file was changed, nothing is opened.
    more: str = ""  # A few lines of our own that run right after it.

    @property
    def tag(self) -> str:
        return f'<script src="{self.name}.js"></script>'

    @cached_property
    def commands(self) -> str:
        """The short page that an agent gets. It never sees the library itself."""
        return (FOLDER / self.name / "commands.md").read_text(encoding="utf-8").strip()

    @cached_property
    def code(self) -> str:
        """What takes the place of the tag."""
        parts = []
        for name, known in self.files.items():
            data = (FOLDER / self.name / name).read_bytes()
            if hashlib.sha256(data).hexdigest() != known:
                raise Refused(f"The file engine/libraries/{self.name}/{name} is not the one that belongs to this app. Get the app again.")
            kind = "style" if name.endswith(".css") else "script"
            parts.append(f"<{kind}>\n{guard(data.decode('utf-8'), kind)}\n</{kind}>")
        return "\n".join([*parts, f"<script>\n{self.more}\n</script>"] if self.more else parts)


def guard(text: str, kind: str = "script") -> str:
    """A text that can stand inside a page, where its own end tag would end it too early."""
    return re.sub(rf"<(?=/{kind}|!--)", r"<\\", text, flags=re.IGNORECASE)


LIBRARIES = {library.name: library for library in [
    Library("chart", "Charts", "Chart.js 4.6.5", "MIT", "chart.js, dist/chart.umd.min.js", {"chart.js": "99af592fbaaca961ba462ba007b9594b87fd57282f030787e8ffaa1508effba8"}),
    Library("tabulator", "Tables", "Tabulator 6.7.1", "MIT", "tabulator-tables, dist/js/tabulator.min.js and dist/css/tabulator.min.css", {"tabulator.css": "ff598d8e961398e09a8e52ab21740e5ed952c84feebbdacec8f8a362dd3f73db", "tabulator.js": "4e218e8d309e9b704089e7808f5484f5257ea645ba4e4808c0ae13969500d55c"}),
    Library("sql", "A database", "sql.js 1.17.0, with SQLite", "MIT, and public domain for SQLite", "sql.js, dist/sql-asm.js", {"sql.js": "324cef184b1de000194bcc8ef31b0d8d1e12f14c6c07a462db21f8eae1840e79"}),
    Library(
        "kontra", "2D games", "Kontra 10.0.2", "MIT", "kontra, kontra.min.js", {"kontra.js": "e9bf6a3b29e8d25132cd971bfd129c0dce8dcca2a51527bb64273b95c389caf0"},
        # The checks know the parts of a game by their names.
        "{ const { draw } = kontra.SpriteClass.prototype; kontra.SpriteClass.prototype.draw = function () { this.context.part = this.name ?? ''; draw.call(this); }; }",
    ),
]}
TAG = re.compile(rf"""<script\b[^>]*\bsrc=["']?(?:\./)?({'|'.join(LIBRARIES)})\.js["'\s>][^<]*</script>""", re.IGNORECASE)


def used(files: dict[str, str]) -> Library | None:
    """The library that a page asks for. Only one goes into a page."""
    found = TAG.search(files.get("index.html", ""))
    return LIBRARIES[found[1].lower()] if found else None


def put_in(page: str) -> str:
    """Put the library that a page asks for into it."""
    return TAG.sub(lambda found: LIBRARIES[found[1].lower()].code, page, count=1)


def license_for(files: dict[str, str]) -> str:
    """A comment for the end of a page that leaves this app. Whoever gets a copy of a library has to get its license too."""
    if not (library := used(files)):
        return ""
    text = (FOLDER / library.name / "LICENSE").read_text(encoding="utf-8").strip()
    return f"\n<!--\nThis page contains {library.version}. Its license:\n\n{text.replace('--', '- -')}\n-->\n"


def keep_tag(old: str, new: str) -> str:
    """A model that writes index.html again can forget the line with the library."""
    found = used({"index.html": old})
    if not found or used({"index.html": new}):
        return new
    place = re.search(r"<script\b|</body>|\Z", new, re.IGNORECASE).start()
    return f"{new[:place]}{found.tag}\n  {new[place:]}"
