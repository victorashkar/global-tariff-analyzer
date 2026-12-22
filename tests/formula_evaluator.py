"""A small evaluator for the Excel formulas the workbook export writes, so that tests can work them out
without Excel or LibreOffice.

It reads cells, ranges (A1:B9, whole columns A:A, on another sheet as 'Chapter 99'!A:A), defined names (of a cell
or of a range),
numbers, text, the operators + - * / ^ & = <> < > <= >= and unary minus (which, as in Excel, binds before ^, so
-2^2 is 4), and the functions SUM, SUMIF, COUNTIF
(an exact criterion), MIN, MAX, ROUND, INT, IF, AND, OR, NOT, ISNUMBER, LEFT, LEN, SEARCH, and INDEX with an exact MATCH. ROUND rounds halves away from zero,
as Excel does. SEARCH finds text without regard to case, as Excel's does, and gives Excel's #VALUE! when it finds
none, which only ISNUMBER may take (it is FALSE); any other use of it raises. Anything else raises, so a formula the evaluator does not know cannot pass by accident.
"""
import math
import re
from decimal import ROUND_HALF_UP, Decimal

from openpyxl.utils import column_index_from_string, range_boundaries

TOKEN = re.compile(r"""\s*(?:
    (?P<string>"(?:[^"]|"")*")
  | (?P<ref>(?:(?:'[^']+'|[A-Za-z_][\w.]*)!)?\$?[A-Z]{1,3}(?:\$?\d+)?(?::\$?[A-Z]{1,3}(?:\$?\d+)?)?(?![\w(]))
  | (?P<number>\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)
  | (?P<function>[A-Z]+)\(
  | (?P<name>[A-Za-z_][\w.]*)
  | (?P<op><>|<=|>=|[-+*/^&=<>(),:])
)""", re.X)


class FormulaError(ValueError):
    pass


def tokens(formula):
    out, at = [], 0
    text = formula.lstrip("=")
    while at < len(text):
        if text[at:].strip() == "":
            break
        match = TOKEN.match(text, at)
        if not match:
            raise FormulaError("cannot read %r at %d" % (text, at))
        kind = match.lastgroup
        out.append((kind, match.group(kind)))
        at = match.end()
    return out


def excel_round(value, digits):
    """Halves away from zero, after cutting float noise below 1e-9 as Excel's 15 significant digits do."""
    exact = Decimal(repr(float(value))).quantize(Decimal("1e-9"), rounding=ROUND_HALF_UP)
    return float(exact.quantize(Decimal(1).scaleb(-int(digits)), rounding=ROUND_HALF_UP))


def number(value):
    if value is None or value == "":
        return 0.0
    if isinstance(value, bool):
        return 1.0 if value else 0.0
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, NotFound):
        raise FormulaError("#VALUE! from SEARCH used as a number")
    raise FormulaError("text %r used as a number" % value)


class NotFound:
    """Excel's #VALUE! from a SEARCH that finds nothing."""

    def __repr__(self):
        return "#VALUE!"


class Range:
    def __init__(self, cells):
        self.cells = cells          # [(sheet, coordinate)]


class Evaluator:
    def __init__(self, workbook):
        self.book = workbook
        self.cache = {}
        self.names = {}
        for name, defined in workbook.defined_names.items():
            sheet, ref = next(iter(defined.destinations))
            self.names[name] = (sheet, ref.replace("$", ""))

    def set(self, sheet, ref, value):
        """Change an input, as a user typing in the cell would; results are worked out again."""
        self.book[sheet][ref].value = value
        self.cache.clear()

    def set_name(self, name, value):
        self.set(*self.names[name], value)

    def name(self, name):
        return self.value(*self.names[name])

    def value(self, sheet, ref):
        key = (sheet, ref)
        if key not in self.cache:
            cell = self.book[sheet][ref]
            self.cache[key] = self.formula(cell.value, sheet) if cell.data_type == "f" else cell.value
        return self.cache[key]

    def formula(self, text, sheet):
        """A referenced cell's formula is parsed in the middle of another's, so the parser's place is kept."""
        outer = getattr(self, "toks", None), getattr(self, "at", 0), getattr(self, "sheet", None)
        self.toks, self.at, self.sheet = tokens(text), 0, sheet
        try:
            result = self.comparison()
            if self.at != len(self.toks):
                raise FormulaError("unexpected %r in %r" % (self.toks[self.at], text))
            return result
        finally:
            self.toks, self.at, self.sheet = outer

    # recursive descent, lowest precedence first
    def peek(self):
        return self.toks[self.at] if self.at < len(self.toks) else (None, None)

    def take(self, expected=None):
        tok = self.peek()
        if expected and tok[1] != expected:
            raise FormulaError("expected %r, found %r" % (expected, tok))
        self.at += 1
        return tok

    def comparison(self):
        left = self.concat()
        while self.peek()[1] in ("=", "<>", "<", ">", "<=", ">="):
            op = self.take()[1]
            right = self.concat()
            left = compare(op, scalar(left), scalar(right))
        return left

    def concat(self):
        left = self.additive()
        while self.peek()[1] == "&":
            self.take()
            left = "%s%s" % (text(scalar(left)), text(scalar(self.additive())))
        return left

    def additive(self):
        left = self.term()
        while self.peek()[1] in ("+", "-"):
            op = self.take()[1]
            right = number(scalar(self.term()))
            left = number(scalar(left)) + right if op == "+" else number(scalar(left)) - right
        return left

    def term(self):
        left = self.power()
        while self.peek()[1] in ("*", "/"):
            op = self.take()[1]
            right = number(scalar(self.power()))
            left = number(scalar(left)) * right if op == "*" else number(scalar(left)) / right
        return left

    def power(self):
        """Excel's ^, read left to right (2^3^2 is 64), after unary minus."""
        left = self.unary()
        while self.peek()[1] == "^":
            self.take()
            left = number(scalar(left)) ** number(scalar(self.unary()))
        return left

    def unary(self):
        if self.peek()[1] == "-":
            self.take()
            return -number(scalar(self.unary()))
        if self.peek()[1] == "+":
            self.take()
            return self.unary()
        return self.primary()

    def primary(self):
        kind, value = self.take()
        if kind == "number":
            return float(value)
        if kind == "string":
            return value[1:-1].replace('""', '"')
        if kind == "ref":
            return self.reference(value)
        if kind == "name":
            if value.upper() in ("TRUE", "FALSE"):
                return value.upper() == "TRUE"
            if value not in self.names:
                raise FormulaError("unknown name %r" % value)
            sheet, ref = self.names[value]
            if ":" in ref:                          # a name for a range, such as Item_842710aa
                return self.reference("'%s'!%s" % (sheet, ref))
            return self.value(sheet, ref)
        if kind == "function":
            return self.call(value)
        if value == "(":
            result = self.comparison()
            self.take(")")
            return result
        raise FormulaError("unexpected %r" % value)

    def reference(self, ref):
        sheet = self.sheet
        if "!" in ref:
            sheet, ref = ref.rsplit("!", 1)
            sheet = sheet.strip("'")
        ref = ref.replace("$", "")
        if ":" not in ref:
            return self.value(sheet, ref)
        low, high = ref.split(":")
        if not any(c.isdigit() for c in ref):      # a whole column
            last = self.book[sheet].max_row
            low, high = "%s1" % low, "%s%d" % (high, last)
        first_col, first_row, last_col, last_row = range_boundaries("%s:%s" % (low, high))
        ws = self.book[sheet]
        return Range([(sheet, ws.cell(r, c).coordinate) for r in range(first_row, last_row + 1)
                      for c in range(first_col, last_col + 1)])

    def arguments(self, lazy=False):
        """Each argument parsed now; with lazy, as (start, end) token spans to evaluate later."""
        args = []
        if self.peek()[1] == ")":
            self.take()
            return args
        while True:
            if lazy:
                start = self.at
                self.skip_argument()
                args.append((start, self.at))
            else:
                args.append(self.comparison())
            if self.take()[1] == ")":
                return args

    def skip_argument(self):
        depth = 0
        while True:
            kind, value = self.peek()
            if value is None:
                raise FormulaError("unbalanced brackets")
            if (value in (",", ")")) and depth == 0 and kind == "op":
                return
            if kind == "function" or value == "(":
                depth += 1
            elif value == ")":
                depth -= 1
            self.at += 1

    def evaluate_span(self, span):
        saved = self.at
        self.at = span[0]
        result = self.comparison()
        if self.at != span[1]:
            raise FormulaError("argument not fully read")
        self.at = saved
        return result

    def call(self, name):
        if name == "IF":
            spans = self.arguments(lazy=True)
            end = self.at
            chosen = spans[1] if truth(scalar(self.evaluate_span(spans[0]))) else (spans[2] if len(spans) > 2 else None)
            result = self.evaluate_span(chosen) if chosen else False
            self.at = end
            return result
        args = self.arguments()
        if name == "SUM":
            return sum(number(v) for v in self.flatten(args) if not isinstance(v, str))
        if name == "MIN":
            return min(number(v) for v in self.flatten(args))
        if name == "MAX":
            return max(number(v) for v in self.flatten(args))
        if name == "ROUND":
            return excel_round(number(scalar(args[0])), number(scalar(args[1])))
        if name == "INT":
            return float(math.floor(number(scalar(args[0]))))
        if name == "AND":
            return all(truth(scalar(a)) for a in args)
        if name == "OR":
            return any(truth(scalar(a)) for a in args)
        if name == "NOT":
            return not truth(scalar(args[0]))
        if name == "ISNUMBER":
            value = scalar(args[0])
            return isinstance(value, (int, float)) and not isinstance(value, bool)
        if name == "SUMIF":
            where, criterion, totals = args
            criterion = scalar(criterion)
            return sum(number(self.value(*cell)) for test, cell in zip(where.cells, totals.cells)
                       if self.value(*test) is not None and compare("=", self.value(*test), criterion))
        if name == "COUNTIF":
            where, criterion = args[0], scalar(args[1])
            return float(sum(1 for cell in where.cells if self.value(*cell) is not None
                             and compare("=", text(self.value(*cell)), text(criterion))))
        if name == "LEFT":
            return text(scalar(args[0]))[:int(number(scalar(args[1]))) if len(args) > 1 else 1]
        if name == "SEARCH":
            at = text(scalar(args[1])).lower().find(text(scalar(args[0])).lower())
            return float(at + 1) if at >= 0 else NotFound()
        if name == "LEN":
            return float(len(text(scalar(args[0]))))
        if name == "MATCH":
            wanted, where, how = scalar(args[0]), args[1], number(scalar(args[2]))
            if how != 0:
                raise FormulaError("only exact MATCH (0) is known to the evaluator")
            for position, cell in enumerate(where.cells, 1):
                found = self.value(*cell)
                if found is not None and compare("=", found, wanted):
                    return float(position)
            raise FormulaError("MATCH found no %r (Excel shows #N/A)" % wanted)
        if name == "INDEX":
            where, position = args[0], int(number(scalar(args[1])))
            if not 1 <= position <= len(where.cells):
                raise FormulaError("INDEX out of range (Excel shows #REF!)")
            return self.value(*where.cells[position - 1])
        raise FormulaError("function %s is not known to the evaluator" % name)

    def flatten(self, args):
        for arg in args:
            if isinstance(arg, Range):
                for cell in arg.cells:
                    value = self.value(*cell)
                    if value is not None and not isinstance(value, str):
                        yield value
            else:
                yield arg


def scalar(value):
    if isinstance(value, Range):
        raise FormulaError("a range used as one value")
    return value


def truth(value):
    if isinstance(value, str):
        raise FormulaError("text %r used as TRUE or FALSE" % value)
    return bool(number(value))


def text(value):
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def compare(op, left, right):
    left = "" if left is None and isinstance(right, str) else left
    right = "" if right is None and isinstance(left, str) else right
    if isinstance(left, str) and isinstance(right, str):
        left, right = left.lower(), right.lower()
    elif isinstance(left, str) or isinstance(right, str):
        return op == "<>"
    else:
        left, right = number(left), number(right)
    return {"=": left == right, "<>": left != right, "<": left < right, ">": left > right,
            "<=": left <= right, ">=": left >= right}[op]
