"""A small reader of TMDL, the text format of a Power BI semantic model (powerbi/*.SemanticModel/definition/).

It reads what the tests check and nothing more: tables with their columns, measures and partitions, the
relationships, the named expressions (parameters) and the `ref` lines of model.tmdl. TMDL nests by tabs: an
object at one depth, its properties one tab deeper, and a multi-line expression (a measure's DAX, a partition's
M) two tabs deeper than the line that opens it with `=`. Lines starting with /// describe the next object.
"""
import re
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Table:
    name: str
    columns: dict = field(default_factory=dict)      # name: {property: value}
    measures: dict = field(default_factory=dict)     # name: {"expression": DAX, property: value}
    partitions: dict = field(default_factory=dict)   # name: {"kind": "m" or "calculated", "source": text, ...}
    properties: dict = field(default_factory=dict)


@dataclass
class Model:
    tables: dict = field(default_factory=dict)
    relationships: dict = field(default_factory=dict)   # name: {fromColumn, toColumn, property: value}
    expressions: dict = field(default_factory=dict)     # name: M text
    refs: list = field(default_factory=list)            # ("table" or "expression", name) of model.tmdl
    properties: dict = field(default_factory=dict)      # {"model": {...}, "database": {...}}


class TmdlError(ValueError):
    pass


def read_name(text):
    """(name, the rest of the line): a name in single quotes ('' for a quote) or one bare word."""
    text = text.strip()
    if text.startswith("'"):
        out, i = "", 1
        while True:
            j = text.find("'", i)
            if j < 0:
                raise TmdlError("unclosed quote in %r" % text)
            if text[j + 1:j + 2] == "'":
                out, i = out + text[i:j] + "'", j + 2
            else:
                return out + text[i:j], text[j + 1:].strip()
    match = re.match(r"[^\s=]+", text)
    if not match:
        raise TmdlError("no name in %r" % text)
    return match.group(0), text[match.end():].strip()


def depth(line):
    return len(line) - len(line.lstrip("\t"))


def read(definition):
    """Model of every .tmdl file under the definition folder."""
    model = Model()
    for path in sorted(Path(definition).rglob("*.tmdl")):
        _read_file(path, model)
    return model


def _read_file(path, model):
    lines = path.read_text(encoding="utf-8").splitlines()
    for number, line in enumerate(lines, 1):
        if line.strip() and line.startswith(" "):
            raise TmdlError("%s:%d is indented with spaces, not tabs" % (path.name, number))
    i = 0
    table = target = None

    def block(rest, limit):
        """The expression after `=`: the rest of the line, or the lines deeper than `limit` that follow."""
        nonlocal i
        if rest:
            return rest
        body = []
        while i < len(lines) and (not lines[i].strip() or depth(lines[i]) > limit):
            body.append(lines[i])
            i += 1
        indent = min((depth(b) for b in body if b.strip()), default=0)
        return "\n".join(b[indent:] for b in body).strip()

    while i < len(lines):
        line = lines[i]
        i += 1
        text = line.strip()
        if not text or text.startswith("///"):
            continue
        level = depth(line)
        keyword, _, rest = text.partition(" ")
        if level == 0:
            table = target = None
            if keyword == "table":
                name, _ = read_name(rest)
                table = target = model.tables.setdefault(name, Table(name))
                target = table.properties
            elif keyword == "relationship":
                name, _ = read_name(rest)
                target = model.relationships.setdefault(name, {})
            elif keyword == "expression":
                name, after = read_name(rest)
                if not after.startswith("="):
                    raise TmdlError("%s: expression %s has no =" % (path.name, name))
                model.expressions[name] = block(after[1:].strip(), 0)
            elif keyword == "ref":
                kind, _, named = rest.partition(" ")
                model.refs.append((kind, read_name(named)[0]))
            elif keyword in ("model", "database"):
                target = model.properties.setdefault(keyword, {})
            else:
                raise TmdlError("%s: unknown object %r" % (path.name, keyword))
        elif level == 1 and table is not None and keyword in ("measure", "column", "partition"):
            name, after = read_name(rest)
            if keyword == "measure":
                if not after.startswith("="):
                    raise TmdlError("%s: measure %s has no =" % (path.name, name))
                target = table.measures[name] = {"expression": block(after[1:].strip(), 2)}
            elif keyword == "column":
                target = table.columns[name] = {}
            else:
                target = table.partitions[name] = {"kind": after.lstrip("=").strip()}
        elif level == 1 and table is not None and keyword in ("annotation", "hierarchy", "extendedProperty"):
            target = {}                                  # read past, not kept
        elif level == 1 and table is not None:
            target = table.properties
            key, colon, value = text.partition(":")
            target[key.strip()] = value.strip() if colon else True
        elif target is not None:
            if text.startswith("source =") or re.match(r"extendedProperty .+ =$", text):
                key, _, after = text.partition("=")
                target[key.strip()] = block(after.strip(), level)
            elif ":" in text:
                key, _, value = text.partition(":")
                target[key.strip()] = value.strip()
            else:
                target[text] = True
        else:
            raise TmdlError("%s:%d: %r is outside any object" % (path.name, i, text))
    return model


# DAX references.

STRING = re.compile(r'"(?:[^"]|"")*"')
QUALIFIED = re.compile(r"(?:'((?:[^']|'')+)'|\b([A-Za-z_][\w]*))\[([^\]]+)\]")
BARE = re.compile(r"\[([^\]]+)\]")


def references(dax):
    """({(table, column)}, {measure}) a DAX expression names. A bare [name] is a measure, except the [@name]
    columns an expression adds itself with ADDCOLUMNS."""
    code = STRING.sub('""', dax)
    qualified = {((quoted or bare).replace("''", "'"), column) for quoted, bare, column in QUALIFIED.findall(code)}
    rest = QUALIFIED.sub(" ", code)
    measures = {name for name in BARE.findall(rest) if not name.startswith("@")}
    return qualified, measures
