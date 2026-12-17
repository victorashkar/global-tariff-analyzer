"""Plain SVG charts built as strings, so they can be tested and need no chart library.

Every chart has a text title for screen readers, a tooltip on each mark, and a table
with the same numbers next to it on the page.
"""
from html import escape

BLUE, ORANGE, INK, MUTED, GRID, WHITE = "#2a6fbb", "#c2571a", "#1d2733", "#5b6673", "#dfe4ea", "#fff"
# On the web pages the stylesheet paints each mark from its theme's token by these class names (f- fill, s- stroke),
# so the charts follow the light and the dark theme; the fill and stroke attributes stay for the SVG on its own.
TOKEN = {BLUE: "series-1", ORANGE: "series-2", INK: "ink", MUTED: "muted", GRID: "grid", WHITE: "surface"}


def paint(kind, color):
    """The class attribute that ties a fill ("f") or stroke ("s") colour to its token."""
    return ' class="%s-%s"' % (kind, TOKEN[color])
LABEL = 225      # wide enough for the longest industry name
WIDTH = 720
RIGHT = 70


def nice_step(span, target=5):
    """A round step (1, 2 or 5 times a power of ten) giving about `target` intervals."""
    if span <= 0:
        return 1.0
    power = 10.0 ** _floor_log10(span / target)
    for factor in (1, 2, 5, 10):
        if span / (factor * power) <= target:
            return factor * power
    return 10 * power


def _floor_log10(x):
    n = 0
    while x >= 10:
        x, n = x / 10, n + 1
    while x < 1:
        x, n = x * 10, n - 1
    return n


def ticks(low, high):
    step = nice_step(high - low)
    out, i = [], int(low // step)
    while i * step <= high + 1e-9:
        if i * step >= low - 1e-9:
            out.append(round(i * step, 10))
        i += 1
    return out


def _text(x, y, text, anchor="start", size=12, fill=INK, weight="normal"):
    return ('<text x="%.1f" y="%.1f" text-anchor="%s" font-size="%d" fill="%s"%s font-weight="%s">%s</text>'
            % (x, y, anchor, size, fill, paint("f", fill), weight, escape(str(text))))


def _frame(title, height, body):
    return ('<svg class="chart" viewBox="0 0 %d %d" role="img" aria-label="%s" '
            'xmlns="http://www.w3.org/2000/svg" font-family="system-ui, sans-serif">%s</svg>'
            % (WIDTH, height, escape(title, quote=True), "".join(body)))


def _scale(low, high):
    plot = WIDTH - LABEL - RIGHT
    return lambda v: LABEL + (v - low) / ((high - low) or 1) * plot


def _grid(x, low, high, top, bottom, unit):
    out = []
    for t in ticks(low, high):
        out.append('<line x1="%.1f" x2="%.1f" y1="%d" y2="%d" stroke="%s"%s/>'
                   % (x(t), x(t), top, bottom, GRID, paint("s", GRID)))
        out.append(_text(x(t), bottom + 15, "%g%s" % (t, unit), "middle", 11, MUTED))
    return out


def legend(entries, y=14):
    out, x = [], LABEL
    for color, label in entries:
        out.append('<rect x="%d" y="%d" width="11" height="11" rx="2" fill="%s"%s/>' % (x, y - 10, color, paint("f", color)))
        out.append(_text(x + 16, y, label, size=12))
        x += 26 + 7 * len(label)
    return out


def bars(title, rows, label):
    """rows: [(name, value)] with values of zero or more; label writes a value for the reader."""
    if not rows:
        return ""
    high = max([value for _, value in rows] + [1e-9]) * 1.05
    x, top, row_height = _scale(0, high), 6, 26
    body = []
    for i, (name, value) in enumerate(rows):
        y = top + i * row_height
        body.append(_text(LABEL - 8, y + 16, name, "end"))
        body.append('<rect x="%d" y="%d" width="%.1f" height="16" rx="3" fill="%s"%s><title>%s: %s</title></rect>'
                    % (LABEL, y + 3, max(x(value) - LABEL, 1), BLUE, paint("f", BLUE), escape(name),
                       escape(label(value))))
        body.append(_text(x(value) + 4, y + 16, label(value), size=11, fill=MUTED))
    return _frame(title, top + row_height * len(rows) + 6, body)


def paired_bars(title, rows, names, unit="%"):
    """rows: [(label, first, second)]; None is drawn as the words "no data", never as a zero bar."""
    if not rows:
        return ""
    values = [v for r in rows for v in r[1:] if v is not None]
    high = max(values + [1.0]) * 1.05
    x, top, row_height = _scale(0, high), 28, 34
    bottom = top + row_height * len(rows)
    body = legend([(BLUE, names[0]), (ORANGE, names[1])]) + _grid(x, 0, high, top, bottom, unit)
    for i, (label, *pair) in enumerate(rows):
        y = top + i * row_height
        body.append(_text(LABEL - 8, y + 21, label, "end"))
        for j, (value, color) in enumerate(zip(pair, (BLUE, ORANGE))):
            bar_y = y + 4 + j * 14
            if value is None:
                body.append(_text(LABEL + 4, bar_y + 10, "no data", size=10, fill=MUTED))
                continue
            body.append('<rect x="%d" y="%d" width="%.1f" height="12" rx="3" fill="%s"%s><title>%s, %s: %.2f%s</title>'
                        '</rect>' % (LABEL, bar_y, max(x(value) - LABEL, 1), color, paint("f", color), escape(label),
                                     escape(names[j]), value, unit))
            body.append(_text(x(value) + 4, bar_y + 10, "%.1f" % value, size=10, fill=MUTED))
    return _frame(title, bottom + 22, body)


def intervals(title, rows, unit=""):
    """rows: [(label, low, middle, high)]: a line from low to high with a dot, and a zero line."""
    rows = [r for r in rows if None not in r]
    if not rows:
        return ""
    low = min([r[1] for r in rows] + [0.0])
    high = max([r[3] for r in rows] + [0.0])
    pad = (high - low) * 0.04 or 1
    low, high = low - (pad if low < 0 else 0), high + pad
    x, top, row_height = _scale(low, high), 8, 28
    bottom = top + row_height * len(rows)
    body = _grid(x, low, high, top, bottom, unit)
    body.append('<line x1="%.1f" x2="%.1f" y1="%d" y2="%d" stroke="%s"%s stroke-width="1.5"/>'
                % (x(0), x(0), top, bottom, MUTED, paint("s", MUTED)))
    for i, (label, a, middle, b) in enumerate(rows):
        y = top + i * row_height + row_height / 2
        tip = "%s: %.2f (%.2f to %.2f)%s" % (label, round(middle, 2) + 0.0, a, b, unit)
        body.append(_text(LABEL - 8, y + 4, label, "end"))
        body.append('<g><title>%s</title><line x1="%.1f" x2="%.1f" y1="%.1f" y2="%.1f" stroke="%s"%s '
                    'stroke-width="2"/><circle cx="%.1f" cy="%.1f" r="5" fill="%s" stroke="%s" class="f-series-1 '
                    's-surface" stroke-width="2"/></g>'
                    % (escape(tip), x(a), x(b), y, y, BLUE, paint("s", BLUE), x(middle), y, BLUE, WHITE))
        body.append(_text(WIDTH - RIGHT + 8, y + 4, "%.2f" % (round(middle, 2) + 0.0), size=11, fill=MUTED))
    return _frame(title, bottom + 22, body)
