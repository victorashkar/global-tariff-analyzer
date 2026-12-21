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


def legend(entries, y=14, x=LABEL):
    out = []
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


def lines(title, xs, series, x_unit="", y_range=(0.0, 1.0), band=None, marker=None, guides=()):
    """Lines over shared xs. series: [(name, [y or None])]; a None leaves a gap, never a zero. band: (from x, to x,
    words) shaded behind the lines. guides: [(x, words)], a dashed upright line at each x with its words beside it,
    the lowest first. marker: the x of a vertical line with a dot on each series, which a script can
    move: the svg's data-plot gives the plot box and the ranges (left right top bottom x-low x-high y-low y-high)."""
    if not xs or not series:
        return ""
    left, right, top, bottom, height = 56, WIDTH - 24, 34, 254, 284
    x_low, x_high = xs[0], xs[-1]
    y_low, y_high = y_range

    def x(v):
        return left + (v - x_low) / ((x_high - x_low) or 1) * (right - left)

    def y(v):
        return bottom - (v - y_low) / ((y_high - y_low) or 1) * (bottom - top)
    colours, dashes = (BLUE, ORANGE), ("", ' stroke-dasharray="7 4"')
    body = legend([(colours[i], name) for i, (name, _) in enumerate(series)], x=left)
    if band:
        body.append('<rect x="%.1f" y="%d" width="%.1f" height="%d" fill="%s"%s fill-opacity="0.5"/>'
                    % (x(band[0]), top, x(band[1]) - x(band[0]), bottom - top, GRID, paint("f", GRID)))
        body.append(_text((x(band[0]) + x(band[1])) / 2, top + 14, band[2], "middle", 11, MUTED))
    for t in ticks(y_low, y_high):
        body.append('<line x1="%d" x2="%d" y1="%.1f" y2="%.1f" stroke="%s"%s/>' % (left, right, y(t), y(t), GRID,
                                                                                 paint("s", GRID)))
        body.append(_text(left - 6, y(t) + 4, "%g" % t, "end", 11, MUTED))
    for t in ticks(x_low, x_high):
        body.append(_text(x(t), bottom + 16, "%g%s" % (t, x_unit), "middle", 11, MUTED))
    body.append('<line x1="%d" x2="%d" y1="%d" y2="%d" stroke="%s"%s/>' % (left, right, bottom, bottom, MUTED,
                                                                         paint("s", MUTED)))
    for i, (at, words) in enumerate(guides):
        body.append('<line class="guide s-muted" x1="%.1f" x2="%.1f" y1="%d" y2="%d" stroke="%s" stroke-width="1" '
                    'stroke-dasharray="3 3"/>' % (x(at), x(at), top, bottom, MUTED))
        # Labels climb from the axis so that two guides close together do not write over each other.
        right_of = x(at) < (left + right) / 2
        body.append(_text(x(at) + (4 if right_of else -4), bottom - 8 - 14 * i, words, "start" if right_of else "end",
                          11, MUTED))
    for i, (name, values) in enumerate(series):
        runs, run = [], []
        for xv, yv in zip(xs, values):
            if yv is None:
                runs, run = runs + [run] if run else runs, []
            else:
                run.append("%.1f,%.1f" % (x(xv), y(yv)))
        runs += [run] if run else []
        for points in runs:
            body.append('<polyline points="%s" fill="none" stroke="%s"%s stroke-width="2.5" stroke-linejoin="round"%s>'
                        '<title>%s</title></polyline>' % (" ".join(points), colours[i], paint("s", colours[i]),
                                                          dashes[i], escape(name)))
    if marker is not None:
        # The marker is drawn at x = 0 and its dots at y = 0, and moved into place by CSS transforms, so that a
        # script moving them gets the stylesheet's transition (none under reduced motion).
        body.append('<g id="chart-marker" class="marker" style="transform: translate(%.1fpx, 0px)"><line x1="0" x2="0" '
                    'y1="%d" y2="%d" stroke="%s"%s stroke-width="1.5"/>' % (x(marker[0]), top, bottom, INK,
                                                                          paint("s", INK)))
        for i, value in enumerate(marker[1]):
            body.append('<circle id="chart-marker-%d" cx="0" cy="0" r="5" fill="%s" stroke="%s" class="f-%s s-surface" '
                        'stroke-width="2" style="transform: translate(0px, %.1fpx)"%s/>'
                        % (i, colours[i], WHITE, TOKEN[colours[i]], y(value if value is not None else y_low),
                           ' visibility="hidden"' if value is None else ""))
        body.append("</g>")
    svg = _frame(title, height, body)
    return svg.replace('<svg class="chart"', '<svg class="chart" data-plot="%d %d %d %d %g %g %g %g"'
                       % (left, right, top, bottom, x_low, x_high, y_low, y_high), 1)
