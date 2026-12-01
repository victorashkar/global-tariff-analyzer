"""How figures are written on the pages."""


def money(value):
    if value is None:
        return "no data"
    if abs(value) < 0.5:
        return "$0"                               # also keeps a rounding error from showing as -$0
    sign, value = ("-" if value < 0 else ""), abs(value)
    for size, word in ((1e12, "trillion"), (1e9, "billion"), (1e6, "million"), (1e3, "thousand")):
        if value >= size:
            return "%s$%.1f %s" % (sign, value / size, word)
    return "%s$%.0f" % (sign, value)


def dollars(value):
    """Full amount in cents, for a worksheet that must add up on the page."""
    return "%s$%s" % ("-" if value < 0 else "", format(abs(value), ",.2f"))


def pct(value, digits=2):
    return "no data" if value is None else "%.*f%%" % (digits, value)


def fixed(value, digits=2):
    """Rounded text without a negative zero."""
    return "no data" if value is None else "%.*f" % (digits, round(value, digits) + 0.0)


def day_text(yyyymmdd):
    s = str(yyyymmdd or "")
    return "%s-%s-%s" % (s[:4], s[4:6], s[6:]) if s else ""
