"""Every percentage in docs/WORKED_EXAMPLE_ORIGIN.md is recomputed here."""
import re

import pytest

from tariffatlas.customs.regional_value import AGREEMENTS, Costs, qualify
from tariffatlas.paths import ROOT

DOC = (ROOT / "docs" / "WORKED_EXAMPLE_ORIGIN.md").read_text(encoding="utf-8")


def section(letter):
    body = re.search(r"^## %s\. .*?(?=^## )" % letter, DOC, re.S | re.M).group(0)
    rows = re.findall(r"^\| ([a-z -]+) \| [^|]+ \| ([\d.]+)% \| ([\d.]+)% \| (yes|no) \|$", body, re.M)
    return {method: (float(content), float(threshold), passes == "yes") for method, content, threshold, passes in rows}


@pytest.mark.parametrize("letter,agreement,motor", [("A", "KORUS", 4000), ("B", "KORUS", 5600), ("C", "USMCA", 4000)])
def test_the_tables_are_what_the_program_computes(letter, agreement, motor):
    costs = Costs(value=10000, non_originating=motor, originating=3000, total_cost=9000, excluded_costs=1000)
    tests, skipped = qualify(costs, AGREEMENTS[agreement].thresholds)
    printed = section(letter)
    assert not skipped and len(printed) == len(tests) == 2
    for test in tests:
        assert printed[test.score.method] == (pytest.approx(test.score.content, abs=0.005), test.threshold,
                                              test.passes)


def test_the_margin_sentences():
    costs = Costs(10000, 4000, 3000)
    tests, _ = qualify(costs, AGREEMENTS["KORUS"].thresholds)
    assert tests[0].score.margin(tests[0].threshold) == 1500 and "so $1,500 more" in DOC
    assert tests[1].score.margin(tests[1].threshold) == -500 and "$500 short" in DOC
