"""The screenshot script shoots the pages the README shows, and each shot's starting element is on its page."""
import re
import struct
from pathlib import Path

import pytest

from screenshots import OUT, PAGES, SHOTS, THEMES, clip_for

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
    for name, _, _, width, height, _ in SHOTS:
        assert png_size(OUT / ("%s.png" % name)) == (width, height)


def test_every_page_is_shot_in_both_themes():
    assert THEMES == ("light", "dark") and len(SHOTS) == 2 * len(PAGES)
    assert {(name, theme) for name, *_, theme in SHOTS} == \
        {(name, "light") for name, *_ in PAGES} | {(name + "_dark", "dark") for name, *_ in PAGES}


def dark_share(path):
    """The share of the image's pixels darker than mid grey (Pillow comes with python-pptx)."""
    from PIL import Image
    with Image.open(path) as image:
        grey = image.convert("L").reduce(4)
    pixels = list(grey.getdata())
    return sum(p < 128 for p in pixels) / len(pixels)


@pytest.mark.parametrize("name", [name for name, *_ in PAGES])
def test_the_dark_shots_are_mostly_dark_and_the_light_ones_mostly_light(name):
    assert dark_share(OUT / ("%s.png" % name)) < 0.3
    assert dark_share(OUT / ("%s_dark.png" % name)) > 0.7


@pytest.mark.parametrize("name,path,selector", [shot[:3] for shot in PAGES], ids=[shot[0] for shot in PAGES])
def test_each_shot_page_answers_and_has_its_element(browser, name, path, selector):
    page = browser.text(path)
    if selector:
        assert 'id="%s"' % selector.lstrip("#") in page
    if name == "shipment":
        assert "$7,985.70" in page  # the figure the README quotes from this shot
