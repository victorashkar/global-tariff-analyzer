"""Reads what a user typed into a page."""

MAX_POINTS = 300.0


def read_points(text, default=None):
    """A rate typed by the user. Raises ValueError with a message meant for the page."""
    if text is None or text.strip() == "":
        return default
    try:
        value = float(text)
    except ValueError:
        raise ValueError("Enter the rate as a number, for example 25.")
    if not 0 <= value <= MAX_POINTS:              # also refuses nan and infinity
        raise ValueError("Enter a rate between 0 and %d." % MAX_POINTS)
    return value
