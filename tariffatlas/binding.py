"""Binding overhang: how far a country could raise its MFN tariffs before breaking its WTO bindings.

A bound rate is the ceiling a WTO member has committed not to exceed for a tariff line; the applied MFN rate is
what it charges now. Where the bound rate is well above the applied one, the country can raise its tariffs, for
example in retaliation, without breaking a commitment. The overhang compares the two simple averages of one
group and year, both computed by WITS.

The same rules as the dbt mart warehouse/models/marts/binding_overhang.sql (a test holds the two together):

    fully bound      at least 99 lines in 100 bound, bound average not below the applied one: overhang given.
    partly bound     more than 1 line in 100 unbound: no overhang. Unbound lines have no ceiling at all, and the
                     bound average covers only the bound lines while the applied one covers every line.
    not comparable   fully bound but the bound average is below the applied one. Bindings forbid that line by line,
                     so the averages are not measured alike (most likely duties stated per unit); not negative room.
    unbound          no line bound.
    no applied rate  no MFN average for the bound year.
"""
FULLY_BOUND = 99.0
GROUPS = ("All Products", "Manufactured products", "Primary products")

WHY_NOT = {
    "partly bound": "%(unbound)s%% of lines are unbound, with no ceiling at all, so one overhang cannot be given",
    "not comparable": "the bound average (%(bound)s%%) is below the applied one (%(mfn)s%%), which bindings forbid "
                      "line by line, so the two averages are not measured alike (most likely duties stated per unit) "
                      "and their difference is not room",
    "unbound": "no tariff line is bound",
    "no applied rate": "no MFN average for %(year)s, the year of the bound average",
}


def _round(value):
    return None if value is None else round(value + 0.0, 2)


def judge(row):
    """row: reporter, product_group, year, bound_simple, bound_lines_share, mfn_simple (numbers or None).
    Returns the row with binding, overhang, gap_of_averages and unbound_lines_share added."""
    bound, share, mfn = row["bound_simple"], row["bound_lines_share"], row["mfn_simple"]
    gap = None if bound is None or mfn is None else bound - mfn
    if share is None or share == 0:
        binding = "unbound"
    elif share < FULLY_BOUND:
        binding = "partly bound"
    elif mfn is None:
        binding = "no applied rate"
    elif bound < mfn:
        binding = "not comparable"
    else:
        binding = "fully bound"
    return dict(row, binding=binding, overhang=_round(gap) if binding == "fully bound" else None,
                gap_of_averages=_round(gap), unbound_lines_share=None if share is None else _round(100 - share))


def why_not(judged):
    """A sentence saying why a judged row has no overhang, or None when it has one."""
    if judged["overhang"] is not None:
        return None
    return WHY_NOT[judged["binding"]] % {"unbound": judged["unbound_lines_share"], "bound": judged["bound_simple"],
                                         "mfn": judged["mfn_simple"], "year": judged["year"]}
