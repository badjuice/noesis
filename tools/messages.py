"""Translation helper that needs no GNU gettext (Windows-friendly).

    python tools/messages.py extract   # update locale/pt/LC_MESSAGES/django.po, keeping existing translations
    python tools/messages.py compile   # build django.mo from it (uses Babel, from requirements-dev.txt)
    python tools/messages.py missing   # list strings that still have no translation

It finds {% translate %}, {% blocktranslate %} and _("…") / gettext_lazy("…") in templates and Python
files. Simple on purpose: one string per call, no plurals, no contexts.
"""
import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PO = ROOT / "locale" / "pt" / "LC_MESSAGES" / "django.po"
SKIP = {".venv", "node_modules", "poc-django", "poc-react", "static", "staticfiles", ".devdata", "data", "locale"}

TRANS = re.compile(r"""\{%\s*(?:translate|trans)\s+(["'])(.*?)\1""", re.S)
TRANS_UNDERSCORE = re.compile(r"""_\((["'])(.*?)\1\)""")
BLOCK = re.compile(r"\{%\s*blocktrans(?:late)?\b(.*?)%\}(.*?)\{%\s*endblocktrans(?:late)?\s*%\}", re.S)
GETTEXT_NAMES = {"_", "gettext", "gettext_lazy", "ngettext"}


def files(pattern):
    for p in ROOT.rglob(pattern):
        if not SKIP.intersection(p.relative_to(ROOT).parts):
            yield p


def block_msgid(options, body):
    # Django turns {{ var }} inside blocktranslate into %(var)s; "trimmed" collapses whitespace.
    msg = re.sub(r"\{\{\s*(\w+)\s*\}\}", r"%(\1)s", body)
    if "trimmed" in options:
        msg = " ".join(line.strip() for line in msg.strip().splitlines())
    return msg


def extract():
    found = {}  # msgid -> first location
    for p in files("*.html"):
        text = p.read_text(encoding="utf-8")
        rel = p.relative_to(ROOT).as_posix()
        for m in TRANS.finditer(text):
            found.setdefault(m.group(2), rel)
        for m in TRANS_UNDERSCORE.finditer(text):
            found.setdefault(m.group(2), rel)
        for m in BLOCK.finditer(text):
            found.setdefault(block_msgid(m.group(1), m.group(2)), rel)
    for p in files("*.py"):
        if p.parent.name == "migrations" or p.parent.name == "tools":
            continue
        rel = p.relative_to(ROOT).as_posix()
        tree = ast.parse(p.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in GETTEXT_NAMES
                    and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)):
                found.setdefault(node.args[0].value, rel)
    return found


def esc(s):
    return s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def unesc(s):
    return re.sub(r'\\(.)', lambda m: {"n": "\n", "t": "\t"}.get(m.group(1), m.group(1)), s)


def read_po():
    entries = {}
    if not PO.exists():
        return entries
    text = PO.read_text(encoding="utf-8")
    for m in re.finditer(r'msgid ((?:"(?:[^"\\]|\\.)*"\s*)+)msgstr ((?:"(?:[^"\\]|\\.)*"\s*)+)', text):
        msgid = "".join(unesc(x) for x in re.findall(r'"((?:[^"\\]|\\.)*)"', m.group(1)))
        msgstr = "".join(unesc(x) for x in re.findall(r'"((?:[^"\\]|\\.)*)"', m.group(2)))
        if msgid:
            entries[msgid] = msgstr
    return entries


def write_po(found, old):
    out = [
        "# Noesis — Portuguese translation.",
        "# Edit msgstr lines, then: python tools/messages.py compile",
        'msgid ""', 'msgstr ""',
        '"Content-Type: text/plain; charset=UTF-8\\n"',
        '"Language: pt\\n"',
        '"Plural-Forms: nplurals=2; plural=(n != 1);\\n"', "",
    ]
    for msgid in sorted(found, key=str.lower):
        out += [f"#: {found[msgid]}", f'msgid "{esc(msgid)}"', f'msgstr "{esc(old.get(msgid, ""))}"', ""]
    dropped = [k for k in old if k not in found]
    PO.parent.mkdir(parents=True, exist_ok=True)
    PO.write_text("\n".join(out), encoding="utf-8")
    missing = sum(1 for k in found if not old.get(k))
    print(f"{len(found)} strings, {missing} untranslated, {len(dropped)} no longer used (removed).")


def compile_mo():
    from babel.messages.mofile import write_mo
    from babel.messages.pofile import read_po as babel_read
    with PO.open("rb") as f:
        catalog = babel_read(f, locale="pt")
    with PO.with_suffix(".mo").open("wb") as f:
        write_mo(f, catalog)
    print(f"Wrote {PO.with_suffix('.mo').relative_to(ROOT)}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "extract":
        write_po(extract(), read_po())
    elif cmd == "compile":
        compile_mo()
    elif cmd == "missing":
        for k, v in read_po().items():
            if not v:
                print(k)
    else:
        print(__doc__)
