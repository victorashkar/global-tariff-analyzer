"""Reads what a user typed into a page."""

MAX_POINTS = 300.0


def read_number(text, name, low, high, default=None):
    """A number typed by the user. Raises ValueError with a message meant for the page."""
    if text is None or text.strip() == "":
        return default
    try:
        value = float(text)
    except ValueError:
        raise ValueError("Enter the %s as a number, for example %g." % (name, min(25, high)))
    if not low <= value <= high:                  # also refuses nan and infinity
        raise ValueError("Enter the %s between %g and %g." % (name, low, high))
    return value


def read_points(text, default=None):
    return read_number(text, "rate", 0, MAX_POINTS, default)
