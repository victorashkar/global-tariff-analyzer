"""The screenshot script shoots the pages the README shows, and each shot's starting element is on its page."""
import re
import struct
from pathlib import Path

import pytest

from screenshots import OUT, SHOTS, clip_for

ROOT = Path(__file__).resolve().parent.parent


def png_size(path):
    with open(path, "rb") as image:
        header = image.read(24)
    assert header[:8] == b"\x89PNG\r\n\x1a\n"
    return struct.unpack(">II", header[16:24])


def test_the_clip_starts_a_margin_above_the_element():
    # worked by hand: an element 1,180 px down starts the shot at 1,180 - 16 = 1,164
    assert clip_for(1180.4, 1400, 760) == {"x": 0, "y": 1164, "width": 1400, "height": 760, "scale": 1}
    assert clip_for(None, 1400, 1000)["y"] == 0
    assert clip_for(5, 1400, 760)["y"] == 0  # never above the page


def test_every_shot_is_committed_at_its_size_and_shown_in_the_readme():
    readme = (ROOT / "README.md").read_text()
    shown = set(re.findall(r"!\[[^\]]+\]\(docs/screenshots/(\w+)\.png\)", readme))
    assert shown == {name for name, *_ in SHOTS}
    for name, _, _, width, height in SHOTS:
        assert png_size(OUT / ("%s.png" % name)) == (width, height)


@pytest.mark.parametrize("name,path,selector", [shot[:3] for shot in SHOTS], ids=[shot[0] for shot in SHOTS])
def test_each_shot_page_answers_and_has_its_element(browser, name, path, selector):
    page = browser.text(path)
    if selector:
        assert 'id="%s"' % selector.lstrip("#") in page
    if name == "shipment":
        assert "$7,985.70" in page  # the figure the README quotes from this shot
