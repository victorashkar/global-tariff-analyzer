"""USITC Harmonized Tariff Schedule: chapter 99 headings 9903, and chapters 1 to 97.

Chapter 99 holds the extra US duties that sit on top of the ordinary rate. The
schedule is free text, so this module turns each heading into: which countries it
names, what kind of rate it sets, and how many percentage points.

Being printed in the schedule does not prove a duty is collected: headings of ended
programmes stay in the book. `programs.py` adds that status, with evidence.

Chapters 1 to 97 are kept close to how the export prints them (one line per row, the
rate columns as text); `tariff_book.py` loads them into SQLite.
"""
import html
import json
import re

from . import http

EXPORT_URL = "https://hts.usitc.gov/reststop/exportList?from=9903&to=9904&format=JSON&styles=false"
RELEASE_URL = "https://hts.usitc.gov/reststop/currentRelease"
RELEASE_LIST_URL = "https://hts.usitc.gov/reststop/releaseList"
# One request returns every line of chapters 1 to 97 (heading 0101 up to, not including, 9800).
CHAPTERS_URL = "https://hts.usitc.gov/reststop/exportList?from=0101&to=9800&format=JSON&styles=false"
CHAPTER_FIELDS = ("htsno", "indent", "description", "units", "general", "special", "other")
PUBLIC_URL = "https://hts.usitc.gov/search?query="

# Names the schedule uses that differ from the map's country names.
ALIASES = {
    "China": "CHN", "Hong Kong, China": "HKG", "Hong Kong": "HKG", "the Bahamas": "BHS",
    "South Korea": "KOR", "Republic of Korea": "KOR", "Korea": "KOR", "Russia": "RUS",
    "Russian Federation": "RUS", "Türkiye": "TUR", "Turkey": "TUR", "Vietnam": "VNM",
    "United Kingdom": "GBR", "Dominican Republic": "DOM", "United Arab Emirates": "ARE",
    "Trinidad and Tobago": "TTO", "Taiwan": "TWN", "Federal Republic of Germany": "DEU",
    "Bosnia and Herzegovina": "BIH", "Côte d'Ivoire": "CIV", "Côte d’Ivoire": "CIV", "Côte d`Ivoire": "CIV", "North Macedonia": "MKD",
    "Democratic Republic of the Congo": "COD", "Equatorial Guinea": "GNQ", "Laos": "LAO",
    "Myanmar": "MMR", "Brunei": "BRN", "Falkland Islands": "FLK", "Syria": "SYR",
    "Moldova": "MDA", "Macau": "MAC", "Burma": "MMR", "Czech Republic": "CZE",
}
EU_PATTERN = re.compile(r"European Union", re.I)
ANY_PATTERN = re.compile(r"products? of any country|of any country", re.I)
BASE = "the duty provided in the applicable subheading"
BASE_PATTERN = r"the duty provided in ?the applicable subheading"


def clean(text):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", text or ""))).strip()


def parse_rate(general):
    """(kind, percentage points).

    additive  ordinary duty plus N points
    total     N points in all; the ordinary duty is absorbed (a ceiling or floor rule)
    none      no extra duty (an exception heading)
    partial   N points on part of the value only
    unread    text this parser does not understand; no number is invented
    """
    text = clean(general).rstrip(".").lower()
    text = text.replace("bthe duty", "the duty")
    if text in ("no change", "free", BASE):
        return "none", 0.0
    match = re.fullmatch(BASE_PATTERN + r"\s*(?:\+|plus)\s*([\d.]+)\s*%", text)
    if match:
        points = float(match.group(1))
        return ("additive", points) if points else ("none", 0.0)
    match = re.fullmatch(r"([\d.]+)\s*%", text)
    if match:
        return "total", float(match.group(1))
    match = re.search(r"a duty of ([\d.]+)\s*%\s*upon the value", text)
    if match:
        return "partial", float(match.group(1))
    return "unread", None


def product_of(description):
    """The stretch of text that names the origin, or ''."""
    match = re.search(r"products? of (?:a |an )?(.*?)(?:,? as (?:provided|specified|defined)|,? that (?:are|\(1\))"
                      r"|,? with an ad valorem|;|\(1\)|$)", description)
    return match.group(1) if match else ""


def find_countries(description, names):
    """Set of iso3 codes named as origin; {'EU'} for the Union; {'*'} for any country."""
    text = product_of(description)
    found = set()
    if not text:
        return found
    if re.match(r"any country", text):
        return {"*"}
    if EU_PATTERN.search(text):
        found.add("EU")
    for name in sorted(names, key=len, reverse=True):      # "South Korea" before "Korea"
        pattern = re.compile(r"(?<![\w-])%s(?![\w-])" % re.escape(name))
        if pattern.search(text):
            found.add(names[name])
            text = pattern.sub(" ", text)
    return found


def parse(text, map_names):
    """map_names: {country name: iso3} from the registry."""
    names = dict(map_names, **ALIASES)
    rows = []
    for item in json.loads(text):
        number = item.get("htsno") or ""
        if not re.fullmatch(r"9903\.\d\d\.\d\d", number):
            continue
        description = clean(item["description"])
        kind, points = parse_rate(item.get("general"))
        rows.append({"htsno": number, "description": description,
                     "general": clean(item.get("general")), "kind": kind, "points": points,
                     "countries": sorted(find_countries(description, names)),
                     "url": PUBLIC_URL + number})
    return rows


def fetch(map_names, **kwargs):
    release = json.loads(http.get_text(RELEASE_URL, **kwargs))
    return release, parse(http.get_text(EXPORT_URL, **kwargs), map_names)


def parse_chapters(text):
    """Rows of chapters 1 to 97 with only the fields the book uses, text cleaned, in the export's order.

    Rows without a number are kept: they are the unnumbered headings ("Horses:") that the
    description of the lines under them needs.
    """
    rows = []
    for item in json.loads(text):
        number = (item.get("htsno") or "").strip()
        if number and not re.fullmatch(r"\d{4}(\.\d\d){0,3}", number):
            continue
        if number and not "01" <= number[:2] <= "97":
            continue
        rows.append({"htsno": number, "indent": int(item.get("indent") or 0),
                     "description": clean(item.get("description")),
                     "units": [clean(u) for u in item.get("units") or [] if clean(u)],
                     "general": clean(item.get("general")), "special": clean(item.get("special")),
                     "other": clean(item.get("other"))})
    return rows


def current_release(text):
    """{name, description, title, start} of the release marked current in the release list."""
    for item in json.loads(text):
        if item.get("status") == "current":
            start = item.get("releaseStartDate") or item.get("date") or ""
            month, day, year = start.split("/")
            return {"name": item["name"], "description": item["description"], "title": item["title"],
                    "start": "%s-%s-%s" % (year, month, day)}
    raise ValueError("the release list marks no release as current")


def fetch_chapters(**kwargs):
    release = current_release(http.get_text(RELEASE_LIST_URL, **kwargs))
    return release, parse_chapters(http.get_text(CHAPTERS_URL, **kwargs))
