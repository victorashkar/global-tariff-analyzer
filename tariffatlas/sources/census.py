"""US Census Bureau: US imports from Canada and Mexico by HTS code, special program claimed and rate provision.

Each import line Census publishes carries two codes that together say whether a good entered free under USMCA:

* the rate provision (RATE_PROVISIONS, quoted from CODES_PAGE): on what terms the good entered, free or dutiable,
  and under which column of the schedule. 18 is "articles claiming free entry under special programs", 19 is free
  under a free rate of chapter 99, 61 dutiable at the general rate, 69 dutiable at a chapter 99 rate;
* the country subcode (PROGRAMS, quoted from PROGRAMS_PAGE), which is the special program indicator the importer
  claimed: "S" and "S+" for USMCA, "C" for civil aircraft, "0" for none.

Heading 9903.05.93 (Canada) and 9903.05.94 (Mexico) lift the country-wide duty from goods "entered free of duty
under the United States-Mexico-Canada Agreement" (US note 52(g) and (h)). Here a line counts as claimed when its
program is S or S+ and its rate provision is a free one. The issue that asked for this took "free under a special
program" (rate provisions 18 and 19) to be a USMCA claim for these two partners; `period` keeps both codes, so the
mart usmca_claimed_share gives that figure beside the claimed one and shows how close they are (USMCA_NOTE).

Where the data come from. Census's international trade API (API) has the rate provision as the variable RP, but
every call without a key is answered by a redirect to its "missing key" page (checked on 2026-12-11), and a key
needs a sign-up. The same figures are in the monthly U.S. Imports of Merchandise files, free to download with no
key (MONTHLY_FILE, listed on PAGE): a zip of about 300 MB whose IMP_DETL.TXT (2.5 GB unpacked) has one
fixed-width line (LAYOUT) per 10-digit HTS number, country, subcode, district of entry, district of unlading and
rate provision, with the month's values and the year's to date. `fetch` keeps each zip in the ignored cache;
`detail` reads the Canadian and Mexican lines of its IMP_DETL.TXT, `by_code` adds them up by 6-digit code, program
and rate provision, and `period` takes one file's year to date from another's. Parsing is tested on a stored copy
of real lines (tests/data/census/imp_detl_sample.txt).

The values are imports for consumption (what entered the US market, the base of duty). They are stored one file per
month (data/census/usmca_monthly/YYYY-MM.csv, MONTHLY_FIELDNAMES): a month is its file's year to date less the
year to date of the file before it (`one_month`), and January is its file's year to date alone. Census corrects earlier
months in later files; a correction so lands in the month whose file printed it, and the months of a year still add
up to its latest year to date. The first month stored is April 2025 (FIRST), the first whole month under the duty of
heading 9903.01.10 and its USMCA exemption, in force from March 7, 2025 (Executive Orders 14231 and 14232). Before
it, a claim on a good already free at the general rate saved nothing, and many were not made: in January and
February 2025 no Canadian or Mexican line had rate provision 19. Each file Census publishes after that adds one
month (`months_after`); the dbt model usmca_claims_monthly takes in only the months it does not hold yet.
"""
import zipfile

from . import http

API = "https://api.census.gov/data/timeseries/intltrade/imports/hs"
MONTHLY_FILE = "https://www.census.gov/trade/downloads/%(year)d/Merch/im_m/IMDB%(yy)02d%(month)02d.ZIP"
PAGE = "https://www.census.gov/foreign-trade/data/IMDB.html"
LAYOUT = "https://www.census.gov/foreign-trade/reference/products/layouts/imdb.html"
CODES_PAGE = "https://www.census.gov/foreign-trade/reference/rpcodes.html"
PROGRAMS_PAGE = "https://www.census.gov/foreign-trade/reference/codes/csc.html"
# Census country codes (Schedule C).
PARTNERS = {"CAN": "1220", "MEX": "2010"}
DETAIL = "IMP_DETL.TXT"
# The first month stored, as (year, month); every later month Census publishes follows it.
FIRST = (2025, 4)

# Positions of IMP_DETL.TXT (record length 688), counted from 1 as the layout prints them.
FIELDS = {"commodity": (1, 10), "cty_code": (11, 14), "cty_subco": (15, 16), "rate_prov": (21, 22),
          "year": (23, 26), "month": (27, 28), "con_qy1_yr": (374, 388), "con_qy2_yr": (389, 403),
          "con_val_yr": (404, 418), "dut_val_yr": (419, 433), "cal_dut_yr": (434, 448)}

# Each rate provision code: its kind and Census's definition, quoted from CODES_PAGE. "program" marks the two
# codes the issue took as preferential entries; both are free.
RATE_PROVISIONS = {
    "00": ("free", "Articles entered into bonded warehouses or Foreign Trade Zones, duty not applicable."),
    "10": ("free", "Free under specific provisions for free status prescribed in Rates of Duty columns of HTS "
                   "chapters 01 to 97, inclusive; or free under certain special classification provisions in HTS "
                   "chapter 98 except those referred to, by HTS number, elsewhere in this list of rate provision "
                   "codes."),
    "11": ("free", "Articles entered into the U.S. Virgin Islands from foreign countries for which no duty is "
                   "calculated."),
    "13": ("free", "Free as articles to be processed under bond for exportation, including processes which result in "
                   "articles manufactured or produced in the United States (see HTS number 9813.00.0520); or free "
                   "for manufacture in bonded warehouse and export."),
    "14": ("free", "Free as supplies for certain vessels and aircraft. Includes equipment and repairs to vessels if "
                   "duty remitted."),
    "16": ("free", "Free as articles imported by or for the United States Government which otherwise would be "
                   "dutiable under specific provisions in HTS chapters 01 to 97, inclusive, were it not for the "
                   "following provisions for free entry in HTS chapter 98, subchapter VIII"),
    "17": ("free", "Free for HTS numbers 9817.00.92, 9817.00.94, or 9817.00.96."),
    "18": ("program", "Free under provisions established by legislation, Presidential Proclamation, or administrative "
                      "action not covered by a more specific free rate provision. Free items specified in chapter 99 "
                      "of the HTS and articles claiming free entry under special programs such as the Generalized "
                      "System of Preferences (GSP) are assigned rate provision code 18."),
    "19": ("program", "Free under provisions for the free status prescribed in Rates of Duty columns of HTS chapter "
                      "99."),
    "61": ("dutiable", "Dutiable at rates prescribed in the General Rates of Duty column of HTS chapters 01 to 97, "
                       "inclusive."),
    "62": ("dutiable", "Dutiable at rates prescribed in the Rates of Duty column labeled \"2\" of HTS chapters 01 to "
                       "97, inclusive."),
    "64": ("dutiable", "Dutiable at rates prescribed in the Special Rates of Duty column in HTS chapters 01 to 97, "
                       "inclusive."),
    "69": ("dutiable", "Dutiable at rates prescribed in Chapter 99 of HTS. Duty reported."),
    "70": ("dutiable", "Dutiable at various or special rates prescribed in Rates of Duty columns of HTS chapters 01 "
                       "to 97, inclusive. No duty calculated."),
    "79": ("dutiable", "Dutiable at rates prescribed in Rates of Duty columns of HTS chapter 99. No duty "
                       "calculated."),
}

# The country subcodes (special program indicators) found on Canadian and Mexican lines, quoted from PROGRAMS_PAGE.
# The file pads a one-character code with a space or writes "0" as "00"; `program` gives the code as printed there.
PROGRAMS = {
    "0": "Country of Origin: No special programs claimed",
    "1": "Country of Shipment: Country of Shipment, Country of Origin Unknown",
    "C": "Agreement on Trade in Civil Aircraft",
    "K": "Agreement on Trade in Pharmaceutical Products",
    "L": "Uruguay round Concessions on Intermediate Chemicals for Dyes",
    "S": "U.S. - Mexico-Canada Trade Agreement: Immediate or staged elimination of duties and barriers to trilateral "
         "trade in goods originating in the United States, Mexico, and Canada.",
    "S+": "U.S. - Mexico-Canada Trade Agreement: Designated for certain agricultural tariff rate quota (TRQs) goods, "
          "agricultural staging goods, and textile tariff preference level (TPL) goods.",
}
USMCA = ("S", "S+")

USMCA_NOTE = (
    "A free entry under a special program is taken to be a USMCA claim for Canada and Mexico: a line with rate "
    "provision 18 (articles claiming free entry under special programs) or 19 (free under a free rate of chapter "
    "99, where a USMCA claim lands since the exemption heading is in chapter 99). That is close, because USMCA is "
    "the only trade agreement open to the two partners, but not exact: the same codes hold civil aircraft (program "
    "C) and free chapter 99 entries with no claim at all. Census also prints the program each line claimed, so the "
    "figure used is the dollars entered free with USMCA's indicator S or S+, and the program-code figure is kept "
    "beside it. Claims Customs later denies are still counted, as Census records the entry as filed. And the months "
    "are every month from April 2025 to the latest monthly file Census has published, the first whole month in which "
    "the claim lifted a country-wide duty (heading 9903.01.10, Executive Orders 14231 and 14232, under a condition in "
    "nearly the same words as today's) and every month since.")

FIELDNAMES = ["partner", "hs6", "program", "rate_provision", "kind", "value_usd", "dutiable_usd", "duty_usd"]
MONTHLY_FIELDNAMES = ["year", "month"] + FIELDNAMES
MONTHLY_FOLDER = "usmca_monthly"

# The same monthly files by 10-digit number, in every chapter where a section 232 list the claims are set against
# names lines of 8 and 10 digits (CLAIM_CHAPTERS): passenger vehicles and light trucks (US note 33(b)) and wood
# products (note 37(b), (d) and (f)) in chapters 44, 87 and 94; the steel and aluminum derivatives (note 16(c)) in
# chapters 72, 73, 74 and 76; and medium- and heavy-duty vehicles, buses and their parts (note 38(b), (c) and (i))
# in chapters 40, 70, 73, 83, 84, 85, 87, 90 and 94. A 6-digit code there can hold goods on a list and goods off it
# (8704.21: light trucks and heavier ones; 9401.61: upholstered wooden seats and others; 8483.10: crankshafts for
# trucks and other transmission shafts; 7326.90: steel derivatives and other articles of iron), and the claims of
# the two can differ a great deal; by number, each line's claim is its own, where by code the claims could only be
# split evenly over the code's subheadings. data/census/usmca_monthly_hts10/YYYY-MM.csv, one per month as the
# 6-digit files, read by the dbt model usmca_claims_monthly_hts10; a dbt test holds every line to the 6-digit file
# of its month to the dollar. `claim_chapters` works the chapters out of the stored lists, and a test holds
# CLAIM_CHAPTERS to it, so a list that comes to name a line in another chapter shows.
CLAIM_CHAPTERS = ("40", "44", "70", "72", "73", "74", "76", "83", "84", "85", "87", "90", "94")
# The lists whose 8- and 10-digit entries set CLAIM_CHAPTERS, by list key (data/hts/lists.csv). Note 38(j) is left
# out: it names whole chapters (2 digits) and applies only when the importer certifies the use.
CLAIM_LISTS = ("16c", "33b", "37b", "37d", "37f", "38b", "38c", "38i")


def claim_chapters(list_codes, lists=CLAIM_LISTS):
    """The two-digit chapters of every entry of 8 or 10 digits of `lists` in list_codes (rows of
    data/hts/list_codes.csv), sorted."""
    return tuple(sorted({r["hts_prefix"][:2] for r in list_codes
                         if r["list_key"] in lists and len(r["hts_prefix"]) >= 8}))


HTS10_MONTHLY_FOLDER = "usmca_monthly_hts10"
HTS10_MONTHLY_FIELDNAMES = ["year", "month", "partner", "hts10", "program", "rate_provision", "kind", "value_usd",
                            "dutiable_usd", "duty_usd"]

# The same monthly files by 10-digit number in every chapter of the schedule (ALL_CHAPTERS, 01 to 97; 77 is reserved
# and holds no line), for the latest ALL_MONTHS months only: data/census/usmca_monthly_hts10_all/YYYY-MM.csv, same
# columns as HTS10_MONTHLY_FIELDNAMES. Note 52's unconditional lists name 8-digit subheadings in almost every chapter
# and eight single 10-digit lines (seven of subdivision (b), in chapters 7, 12, 44 and 85, and one of (j)(1)); by
# 6-digit code their share could only be split evenly over the code's subheadings. With every line, the covered
# share of Canada and Mexico is read off the dollars of the listed lines in every chapter (int_note52_line_shares,
# tariffatlas/spark/covered_shares_hts10.py) over the same 12 months as the USMCA claims the scenarios read.
ALL_CHAPTERS = tuple("%02d" % n for n in range(1, 98))
ALL_MONTHS = 12
HTS10_ALL_FOLDER = "usmca_monthly_hts10_all"


def chapter_list(text):
    """The chapters of a comma list such as "01-97" or "07,12,44-46" (each item a chapter or a range of two), as
    sorted two-digit text; ValueError for a chapter outside 01 to 97 or an empty list."""
    out = set()
    for item in (p.strip() for p in str(text).split(",")):
        if not item:
            continue
        first, _, last = item.partition("-")
        low, high = int(first), int(last or first)
        if not 1 <= low <= high <= 97:
            raise ValueError("chapter %r is not within 01 to 97" % item)
        out.update("%02d" % n for n in range(low, high + 1))
    if not out:
        raise ValueError("no chapter in %r" % text)
    return tuple(sorted(out))


def latest_months(last, months=ALL_MONTHS):
    """[(year, month)] of the `months` months up to `last`, both included, oldest first."""
    year, month = last
    out = []
    for _ in range(months):
        out.append((year, month))
        year, month = (year, month - 1) if month > 1 else (year - 1, 12)
    return out[::-1]


class CensusError(http.FetchError):
    """A monthly file could not be read as the layout says."""


def monthly_url(year, month):
    return MONTHLY_FILE % {"year": year, "yy": year % 100, "month": month}


def fetch(year, month, cache):
    """The path of one month's zip, downloaded once into cache (a directory) and kept there."""
    path = cache / ("IMDB%02d%02d.ZIP" % (year % 100, month))
    if not path.exists():
        cache.mkdir(parents=True, exist_ok=True)
        path.write_bytes(http.get(monthly_url(year, month), timeout=1800, retries=2))
    return path


def detail_lines(archive, chapters=None, countries=None):
    """The lines of IMP_DETL.TXT in a monthly zip (a path or a file object), one at a time, as text. chapters (HTS
    chapters as two-digit text) keeps only the lines of those chapters, and countries (Census country codes, such as
    PARTNERS' values) only the lines of those countries, both picked out before decoding."""
    if chapters is None and countries is None:
        return zipped_lines(archive, DETAIL)
    return chapter_detail_lines(archive, chapters, countries)


def chapter_detail_lines(archive, chapters, countries=None):
    wanted = None if chapters is None else {c.encode() for c in chapters}
    first, last = FIELDS["cty_code"]
    places = None if countries is None else {c.encode() for c in countries}
    with zipfile.ZipFile(archive) as zipped:
        name = next((n for n in zipped.namelist() if n.upper() == DETAIL), None)
        if name is None:
            raise CensusError("the monthly file has no %s" % DETAIL)
        with zipped.open(name) as handle:
            for raw in handle:
                if (wanted is None or raw[:2] in wanted) and (places is None or raw[first - 1:last] in places):
                    yield raw.decode("latin-1").rstrip("\r\n")


def field(line, name):
    first, last = FIELDS[name]
    return line[first - 1:last].strip()


def program(subcode):
    """The program indicator as PROGRAMS_PAGE prints it: '00' and '0 ' are '0', 'S ' is 'S'."""
    code = subcode.strip()
    return code.lstrip("0") or "0" if code.isdigit() else code


def detail(lines, partners=PARTNERS):
    """[{partner, commodity, program, rate_provision, year, month, value_usd, dutiable_usd, duty_usd}] of the lines
    of IMP_DETL.TXT whose country is one of partners ({iso3: Census code}). The values are the year's to date, in
    whole dollars. A short line, or a rate provision or program the lists do not define, raises CensusError: the
    layout has changed and nothing should be guessed."""
    by_country = {code: iso3 for iso3, code in partners.items()}
    out = []
    for number, line in enumerate(lines, 1):
        cty = field(line, "cty_code") if line.strip() else None
        if cty not in by_country:
            continue
        if len(line) < FIELDS["cal_dut_yr"][1]:
            raise CensusError("line %d of %s has %d characters, fewer than the layout" % (number, DETAIL, len(line)))
        provision, claimed = field(line, "rate_prov"), program(line[14:16])
        if provision not in RATE_PROVISIONS:
            raise CensusError("line %d has rate provision %r, which Census's list does not define" % (number, provision))
        if claimed not in PROGRAMS:
            raise CensusError("line %d has program %r, which is not in PROGRAMS" % (number, claimed))
        out.append({"partner": by_country[cty], "commodity": field(line, "commodity"), "program": claimed,
                    "rate_provision": provision, "year": int(field(line, "year")), "month": int(field(line, "month")),
                    "value_usd": int(field(line, "con_val_yr")), "dutiable_usd": int(field(line, "dut_val_yr")),
                    "duty_usd": int(field(line, "cal_dut_yr"))})
    return out


def by_code(rows):
    """{(partner, hs6, program, rate provision): {value_usd, dutiable_usd, duty_usd}}: detail rows added up over
    10-digit lines and districts. Every row must be of one year and month."""
    months = {(r["year"], r["month"]) for r in rows}
    if len(months) > 1:
        raise CensusError("the rows are of more than one month: %s" % sorted(months))
    out = {}
    for r in rows:
        key = (r["partner"], r["commodity"][:6], r["program"], r["rate_provision"])
        sums = out.setdefault(key, {"value_usd": 0, "dutiable_usd": 0, "duty_usd": 0})
        for name in sums:
            sums[name] += r[name]
    return out


def by_line(rows, chapters=None):
    """{(partner, hts10, program, rate provision): {value_usd, dutiable_usd, duty_usd}}: detail rows added up over
    districts only, so each 10-digit number keeps its own sums; chapters (two-digit text) keeps the numbers of
    those chapters alone. Every row must be of one year and month, and every number of 10 digits."""
    months = {(r["year"], r["month"]) for r in rows}
    if len(months) > 1:
        raise CensusError("the rows are of more than one month: %s" % sorted(months))
    out = {}
    for r in rows:
        number = r["commodity"]
        if chapters is not None and number[:2] not in chapters:
            continue
        if len(number) != 10 or not number.isdigit():
            raise CensusError("number %r is not of 10 digits" % number)
        sums = out.setdefault((r["partner"], number, r["program"], r["rate_provision"]),
                              {"value_usd": 0, "dutiable_usd": 0, "duty_usd": 0})
        for name in sums:
            sums[name] += r[name]
    return out


def period(later, earlier=None, code="hs6"):
    """[row of FIELDNAMES] for the months after `earlier` up to `later` (both by_code of one year's files, to date):
    later less earlier, key by key. earlier=None keeps the year to date of `later`. A key whose value is 0 in the
    period is dropped; a negative value (a revision between the two files) is kept as it is, so that the sums over
    a code stay those of Census. Sorted by partner, code, program and rate provision. `code` names the column of the
    key's code: "hs6" for by_code, "hts10" for by_line."""
    earlier = earlier or {}
    rows = []
    for key in sorted(set(later) | set(earlier)):
        now, before = later.get(key, {}), earlier.get(key, {})
        values = {name: now.get(name, 0) - before.get(name, 0) for name in ("value_usd", "dutiable_usd", "duty_usd")}
        if not any(values.values()):
            continue
        partner, number, claimed, provision = key
        rows.append(dict({"partner": partner, code: number}, program=claimed, rate_provision=provision,
                         kind=RATE_PROVISIONS[provision][0], **values))
    return rows


def months_after(first, last):
    """[(year, month)] from first to last, both included."""
    year, month = first
    out = []
    while (year, month) <= tuple(last):
        out.append((year, month))
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return out


def previous(year, month):
    """The file whose year to date a month's is taken from: None for January (its year to date is the month)."""
    return None if month == 1 else (year, month - 1)


def one_month(year, number, to_date, before=None, code="hs6"):
    """[row of MONTHLY_FIELDNAMES] of one month: `to_date` (by_code of that month's file) less `before` (by_code of
    the file before it in the same year; None in January), as `period` takes them, with the year and month. With
    code="hts10" the two are by_line and the rows are of HTS10_MONTHLY_FIELDNAMES."""
    return [dict(year=year, month=number, **row) for row in period(to_date, before, code)]


def monthly_name(year, number):
    return "%d-%02d.csv" % (year, number)


# -- Quantities and units of quantity, by 10-digit line ---------------------------------------------------------
#
# Each line of IMP_DETL.TXT also gives the year-to-date quantity of the goods in up to two units (con_qy1_yr and
# con_qy2_yr), and CONCORD.TXT, in the same zip, names those units for every 10-digit number (CONCORD_FIELDS, from
# the layout Documentation/CONCORD.LAY): KG kilograms, NO number, DOZ dozens, L liters, PFL proof liters, BBL
# barrels, and others. COUNTRY.TXT names each country code. `unit_lines` sums the lines of chosen 8-digit
# subheadings over districts, programs and rate provisions to one row per country and 10-digit number, which
# tariffatlas/spark/unit_values_hts8.py adds up to 8-digit subheadings to give each its own unit value. The year
# stored is all of UNITS_YEAR: the December file's year to date.
UNITS_YEAR, UNITS_MONTH = 2025, 12
CONCORD = "CONCORD.TXT"
COUNTRIES = "COUNTRY.TXT"
CONCORD_FIELDS = {"commodity": (1, 10), "unit_qy1": (211, 213), "unit_qy2": (214, 216)}
COUNTRY_FIELDS = {"cty_code": (1, 4), "cty_name": (12, 61)}
UNIT_FIELDNAMES = ["partner", "year", "hts10", "unit1", "quantity1", "unit2", "quantity2", "value_usd"]

# Census country names that are not written as data/countries.csv or Comtrade write them (Schedule C, COUNTRY.TXT),
# with the ISO code of the same territory. Gaza and the West Bank are both PSE, so their lines are added up.
CENSUS_NAMES = {
    "ST PIERRE AND MIQUELON": "SPM", "TURKS AND CAICOS ISLANDS": "TCA", "CAYMAN ISLANDS": "CYM",
    "DOMINICAN REPUBLIC": "DOM", "BRITISH VIRGIN ISLANDS": "VGB", "ST KITTS AND NEVIS": "KNA", "ST LUCIA": "LCA",
    "ST VINCENT AND THE GRENADINES": "VCT", "CURACAO": "CUW", "FALKLAND ISLANDS (ISLAS MALVINAS)": "FLK",
    "FAROE ISLANDS": "FRO", "CZECH REPUBLIC": "CZE", "VATICAN CITY": "VAT", "BOSNIA AND HERZEGOVINA": "BIH",
    "GAZA STRIP ADMINISTERED BY ISRAEL": "PSE", "WEST BANK ADMINISTERED BY ISRAEL": "PSE", "BURMA": "MMR",
    "MACAU": "MAC", "KOREA, NORTH": "PRK", "KOREA, SOUTH": "KOR", "HEARD AND MCDONALD ISLANDS": "HMD",
    "COOK ISLANDS": "COK", "SOLOMON ISLANDS": "SLB", "PITCAIRN ISLANDS": "PCN", "WALLIS AND FUTUNA": "WLF",
    "MARSHALL ISLANDS": "MHL", "COTE D'IVOIRE": "CIV", "CENTRAL AFRICAN REPUBLIC": "CAF", "ST HELENA": "SHN",
    "DEMOCRATIC REPUBLIC OF THE CONGO": "COD", "BRITISH INDIAN OCEAN TERRITORIES": "IOT",
    "FRENCH SOUTHERN AND ANTARCTIC LANDS": "ATF", "NORTHERN MARIANA ISLANDS": "MNP"}


def zipped_lines(archive, wanted):
    """The lines of one text file of a monthly zip (its name in any case), one at a time."""
    with zipfile.ZipFile(archive) as zipped:
        name = next((n for n in zipped.namelist() if n.upper() == wanted), None)
        if name is None:
            raise CensusError("the monthly file has no %s" % wanted)
        with zipped.open(name) as handle:
            for raw in handle:
                yield raw.decode("latin-1").rstrip("\r\n")


def _cut(line, fields, name):
    first, last = fields[name]
    return line[first - 1:last].strip()


def concordance(lines):
    """{10-digit number: (unit of quantity 1, unit of quantity 2)} from CONCORD.TXT; '' where there is none."""
    out = {}
    for line in lines:
        code = _cut(line, CONCORD_FIELDS, "commodity")
        if len(code) == 10 and code.isdigit():
            out[code] = (_cut(line, CONCORD_FIELDS, "unit_qy1"), _cut(line, CONCORD_FIELDS, "unit_qy2"))
    return out


def country_codes(lines, names):
    """{Census country code: ISO3} from COUNTRY.TXT, by the name: `names` ({upper-case name: iso3}, from
    data/countries.csv and Comtrade's partner list), then CENSUS_NAMES. A country found in neither is left out."""
    out = {}
    for line in lines:
        code, name = _cut(line, COUNTRY_FIELDS, "cty_code"), _cut(line, COUNTRY_FIELDS, "cty_name")
        iso3 = names.get(name) or CENSUS_NAMES.get(name)
        if code.isdigit() and iso3:
            out[code] = iso3
    return out


def unit_lines(lines, units, countries, subheadings, year=UNITS_YEAR, month=UNITS_MONTH):
    """[row of UNIT_FIELDNAMES]: the year-to-date value and quantities of every 10-digit line whose 8-digit
    subheading is in `subheadings`, from each country of `countries` ({Census code: iso3}), added up over districts,
    programs and rate provisions. `units` is concordance(); a line of another year or month, a short line, or a
    number the concordance does not name raises CensusError. Sorted by partner and number."""
    sums = {}
    for number, line in enumerate(lines, 1):
        if not line.strip() or line[:8] not in subheadings:
            continue
        iso3 = countries.get(field(line, "cty_code"))
        if iso3 is None:
            continue
        if len(line) < FIELDS["con_val_yr"][1]:
            raise CensusError("line %d of %s has %d characters, fewer than the layout" % (number, DETAIL, len(line)))
        if (int(field(line, "year")), int(field(line, "month"))) != (year, month):
            raise CensusError("line %d is of %s-%s, not %d-%02d" % (number, field(line, "year"), field(line, "month"),
                                                                    year, month))
        code = field(line, "commodity")
        if code not in units:
            raise CensusError("line %d has number %s, which CONCORD.TXT does not name" % (number, code))
        row = sums.setdefault((iso3, code), [0, 0, 0])
        row[0] += int(field(line, "con_qy1_yr"))
        row[1] += int(field(line, "con_qy2_yr"))
        row[2] += int(field(line, "con_val_yr"))
    return [{"partner": iso3, "year": year, "hts10": code, "unit1": units[code][0], "quantity1": q1,
             "unit2": units[code][1], "quantity2": q2, "value_usd": value}
            for (iso3, code), (q1, q2, value) in sorted(sums.items()) if value or q1 or q2]


# The vehicles of a list's tariff-rate quota (data/hts/quotas.csv; note 33(i): 100,000 passenger vehicles of the
# United Kingdom a year under 9903.94.31): the same year-to-date lines as `unit_lines`, of the quota's partner and
# subheadings only, with the quota heading. Quantity 1 of every line of 8703 is a number of vehicles (unit NO).
QUOTA_FILE = "quota_lines_hts10.csv"
QUOTA_FIELDNAMES = ["heading"] + UNIT_FIELDNAMES

# The same lines month by month, for filling the quota in order of entry (the dbt mart quota_fill_monthly): note
# 33(i) limits the quota to 25,000 vehicles a quarter as well as 100,000 a year, so the year's total alone cannot
# say how many cars entered beyond it. Each monthly file's year to date less the file before it (January alone), as
# `one_month` takes the USMCA claims, so the months of the year add up to the December file's year to date, line for
# line (quota_lines_hts10.csv; a dbt test holds them to it). One file of every month of QUOTA_MONTHLY_YEAR.
QUOTA_MONTHLY_FILE = "quota_monthly_hts10.csv"
QUOTA_MONTHLY_FIELDNAMES = ["heading", "partner", "year", "month", "hts10", "unit1", "quantity1", "value_usd"]
QUOTA_MONTHLY_YEAR = 2025
QUOTA_CHAPTER = "87"


def quota_month(heading, year, month, to_date, before=None):
    """[row of QUOTA_MONTHLY_FIELDNAMES] of one month: `to_date` (unit_lines of that month's file, year to date)
    less `before` (unit_lines of the file before it in the same year; None in January), line by line. A line whose
    quantity and value are both 0 in the month is dropped; a negative month (a revision) is kept as it is, so that
    the months still add up to the year. Two files naming one line in different units raise CensusError."""
    now = {(r["partner"], r["hts10"]): r for r in to_date}
    earlier = {(r["partner"], r["hts10"]): r for r in before or []}
    rows = []
    for key in sorted(set(now) | set(earlier)):
        a, b = now.get(key, {}), earlier.get(key, {})
        if a and b and a["unit1"] != b["unit1"]:
            raise CensusError("line %s of %s is in %s, and in %s the month before" % (key[1], key[0], a["unit1"],
                                                                                    b["unit1"]))
        quantity = a.get("quantity1", 0) - b.get("quantity1", 0)
        value = a.get("value_usd", 0) - b.get("value_usd", 0)
        if quantity or value:
            rows.append({"heading": heading, "partner": key[0], "year": year, "month": month, "hts10": key[1],
                         "unit1": (a or b)["unit1"], "quantity1": quantity, "value_usd": value})
    return rows


# The quota's own year. Note 33(i)'s limits of 100,000 vehicles a year and 25,000 a quarter run from January 1, 2026,
# so the 2025 months above are only a stand-in for them. The same lines are read for every month of QUOTA_YEAR that
# Census has published (QUOTA_YEAR_FILE), and, in the same pass but added up on their own, every line of the partner
# whose first six digits are those of a quota subheading, by 6-digit code and month (QUOTA_YEAR_HS6_FILE: one row per
# code and month read, 0 included, so the file also says which months were read). Each of the twelve subheadings of
# note 33(i) is the only 8-digit subheading of its 6-digit code, so the 10-digit lines add up to the 6-digit totals
# month by month to the dollar (the dbt test quota_year_lines_add_up_to_census_hs6); a line read twice or dropped by
# the subheading match shows there.
QUOTA_YEAR = 2026
QUOTA_YEAR_FILE = "quota_monthly_hts10_%d.csv" % QUOTA_YEAR
QUOTA_YEAR_HS6_FILE = "quota_monthly_hs6_%d.csv" % QUOTA_YEAR
QUOTA_HS6_FIELDNAMES = ["heading", "partner", "year", "month", "hs6", "value_usd"]


def quota_hs6(lines, countries, codes, year, month):
    """{(iso3, 6-digit code): year-to-date value} of every line of `countries` ({Census code: iso3}) whose first six
    digits are in `codes`, summed straight from the detail lines (not from unit_lines), 0 for a code with no line. A
    line of another year or month, or a short line, raises CensusError."""
    sums = {(iso3, code): 0 for iso3 in set(countries.values()) for code in codes}
    for number, line in enumerate(lines, 1):
        if not line.strip() or line[:6] not in codes:
            continue
        iso3 = countries.get(field(line, "cty_code"))
        if iso3 is None:
            continue
        if len(line) < FIELDS["con_val_yr"][1]:
            raise CensusError("line %d of %s has %d characters, fewer than the layout" % (number, DETAIL, len(line)))
        if (int(field(line, "year")), int(field(line, "month"))) != (year, month):
            raise CensusError("line %d is of %s-%s, not %d-%02d" % (number, field(line, "year"), field(line, "month"),
                                                                    year, month))
        sums[iso3, line[:6]] += int(field(line, "con_val_yr"))
    return sums


def quota_hs6_month(heading, year, month, to_date, before=None):
    """[row of QUOTA_HS6_FIELDNAMES] of one month: `to_date` (quota_hs6 of that month's file) less `before` (of the
    file before it; None in January), every code kept, 0 included."""
    before = before or {}
    return [{"heading": heading, "partner": iso3, "year": year, "month": month, "hs6": code,
             "value_usd": value - before.get((iso3, code), 0)} for (iso3, code), value in sorted(to_date.items())]


# -- Chapters 44, 87 and 94 by partner and 10-digit number ------------------------------------------------------
#
# The section 232 lists of passenger vehicles and light trucks (US note 33(b), heading 9903.94.01) and of wood
# products (note 37(b), (d) and (f): softwood timber and lumber, upholstered wooden furniture, kitchen cabinets and
# vanities) name codes of 8 and 10 digits in chapters 44, 87 and 94 only. Trade by 6-digit code cannot tell a car
# from a truck in 8703 and 8704, or lumber from other wood in 4407, or an upholstered wooden seat from a metal one in
# 9401. `chapter_lines` reads, for every country, the year-to-date value of each 10-digit line of those chapters
# (added up over districts, programs and rate provisions), and, in the same pass but added up on their own, the
# same lines' totals by 6-digit code. The dbt models stg_census_hts10 and int_vehicles_wood_lines mark each line
# on the two lists or not; a dbt test holds the 10-digit lines to the 6-digit totals, so a line the list join
# dropped or counted twice shows. The year stored is all of 2025, the December file's year to date (LISTS_YEAR).
LISTS_YEAR, LISTS_MONTH = 2025, 12
LIST_CHAPTERS = ("44", "87", "94")
HTS10_FIELDNAMES = ["partner", "year", "hts10", "value_usd"]
HS6_FIELDNAMES = ["partner", "year", "hs6", "value_usd"]
HTS10_FILE = "imports_hts10_ch44_87_94.csv"
HS6_FILE = "imports_hs6_ch44_87_94.csv"


def chapter_lines(lines, countries, chapters=LIST_CHAPTERS, year=LISTS_YEAR, month=LISTS_MONTH):
    """([row of HTS10_FIELDNAMES], [row of HS6_FIELDNAMES]): the year-to-date value of imports for consumption of
    every 10-digit line in `chapters` from each country of `countries` ({Census code: iso3}), added up over
    districts, programs and rate provisions, and the same lines added up by 6-digit code. Two Census countries of
    one ISO code (Gaza and the West Bank) are added up. A line of another year or month, or a short line, raises
    CensusError. A row whose value is 0 is dropped. Sorted by partner and code."""
    by_line, by_code = {}, {}
    for number, line in enumerate(lines, 1):
        if not line.strip() or line[:2] not in chapters:
            continue
        iso3 = countries.get(field(line, "cty_code"))
        if iso3 is None:
            continue
        if len(line) < FIELDS["con_val_yr"][1]:
            raise CensusError("line %d of %s has %d characters, fewer than the layout" % (number, DETAIL, len(line)))
        if (int(field(line, "year")), int(field(line, "month"))) != (year, month):
            raise CensusError("line %d is of %s-%s, not %d-%02d" % (number, field(line, "year"), field(line, "month"),
                                                                    year, month))
        code, value = field(line, "commodity"), int(field(line, "con_val_yr"))
        if len(code) != 10 or not code.isdigit():
            raise CensusError("line %d has number %r, not 10 digits" % (number, code))
        by_line[iso3, code] = by_line.get((iso3, code), 0) + value
        by_code[iso3, code[:6]] = by_code.get((iso3, code[:6]), 0) + value
    return ([{"partner": p, "year": year, "hts10": c, "value_usd": v} for (p, c), v in sorted(by_line.items()) if v],
            [{"partner": p, "year": year, "hs6": c, "value_usd": v} for (p, c), v in sorted(by_code.items()) if v])


# -- Each country's total on every basis, for the reconciliation of Comtrade with the IMF ------------------------
#
# IMP_CTY.TXT of a monthly zip (layout Documentation/IMP_CTY.lay) has one line per country and month with the
# year to date of imports for consumption and of general imports, each as customs value, the import charges
# (freight and insurance to the first US port) and the CIF value (customs value plus charges). The December file's
# year to date is the year. IMP_DETL.TXT gives the same general imports by HTS number, so the lines of HTS chapter
# 98 (special classification provisions: US goods returned, repairs abroad, personal and government goods) and
# chapter 99 (in 2023 and 2025 only 9999.95.0000, Census's estimate of shipments below $2,000 not rolled up into a
# code) can be told apart. These are the figures of the file as Census keeps it today: a year is revised each June
# for three years, so they may differ from what Census first sent to the IMF and UN Comtrade.
TOTALS_YEARS = (2023, 2025)
TOTALS_FILE = "country_totals.csv"
COUNTRY_TOTALS = "IMP_CTY.TXT"
CTY_FIELDS = {"cty_code": (1, 4), "year": (35, 38), "month": (39, 40), "con_val_yr": (326, 340),
              "con_cha_yr": (371, 385), "con_cif_yr": (386, 400), "gen_val_yr": (401, 415),
              "gen_cha_yr": (416, 430), "gen_cif_yr": (431, 445)}
DETAIL_GENERAL = {"gen_val_yr": (509, 523), "gen_cha_yr": (524, 538), "gen_cif_yr": (539, 553)}
TOTALS_FIELDNAMES = ["partner", "year", "general_customs_usd", "general_charges_usd", "general_cif_usd",
                     "consumption_customs_usd", "consumption_charges_usd", "consumption_cif_usd",
                     "chapter98_cif_usd", "chapter99_cif_usd"]
SPECIAL_CHAPTERS = ("98", "99")
# Places Census and the IMF count on their own but UN Comtrade puts inside another partner's area, kept in the
# totals under a code of their own so the reconciliation can name them: Census country 4803, Kosovo, which
# Comtrade's area 688 (Serbia) takes in. XKX is the code the European Commission and the IMF's own lists use.
TOTALS_EXTRA = {"KOSOVO": "XKX"}


def totals_countries(lines, countries):
    """`countries` ({Census code: iso3}) with the places of TOTALS_EXTRA added from COUNTRY.TXT's lines."""
    out = dict(countries)
    for line in lines:
        name = _cut(line, COUNTRY_FIELDS, "cty_name")
        if name in TOTALS_EXTRA:
            out[_cut(line, COUNTRY_FIELDS, "cty_code")] = TOTALS_EXTRA[name]
    return out


def country_totals(cty_lines, detail_lines, countries, year, month=12):
    """[row of TOTALS_FIELDNAMES]: each country's year to date (`year`, through `month`) on every basis from
    IMP_CTY.TXT, with the general imports CIF of its HTS chapter 98 and 99 lines from IMP_DETL.TXT. `countries` is
    {Census code: iso3}; two Census countries of one ISO code (Gaza and the West Bank) are added up, and a code it
    does not name (a region or a group) is left out. A country line of another period raises CensusError, so a
    file of the wrong month is never stored as a year. Sorted by partner."""
    sums = {}
    for number, line in enumerate(cty_lines, 1):
        iso3 = countries.get(_cut(line, CTY_FIELDS, "cty_code"))
        if iso3 is None or not line.strip():
            continue
        if (int(_cut(line, CTY_FIELDS, "year")), int(_cut(line, CTY_FIELDS, "month"))) != (year, month):
            raise CensusError("line %d of %s is of %s-%s, not %d-%02d" % (
                number, COUNTRY_TOTALS, _cut(line, CTY_FIELDS, "year"), _cut(line, CTY_FIELDS, "month"), year, month))
        row = sums.setdefault(iso3, dict.fromkeys(TOTALS_FIELDNAMES[2:], 0))
        for name, column in (("gen_val_yr", "general_customs_usd"), ("gen_cha_yr", "general_charges_usd"),
                             ("gen_cif_yr", "general_cif_usd"), ("con_val_yr", "consumption_customs_usd"),
                             ("con_cha_yr", "consumption_charges_usd"), ("con_cif_yr", "consumption_cif_usd")):
            row[column] += int(_cut(line, CTY_FIELDS, name))
    for line in detail_lines:
        if line[:2] not in SPECIAL_CHAPTERS:
            continue
        iso3 = countries.get(field(line, "cty_code"))
        if iso3 in sums:
            sums[iso3]["chapter%s_cif_usd" % line[:2]] += int(_cut(line, DETAIL_GENERAL, "gen_cif_yr"))
    return [dict(partner=iso3, year=year, **row) for iso3, row in sorted(sums.items())]


def special_lines(archive):
    """The IMP_DETL.TXT lines of HTS chapters 98 and 99 of one monthly zip: the file is 1.7 to 2.5 GB, and these
    are a few tens of thousands of its lines, so they are picked out before decoding."""
    with zipfile.ZipFile(archive) as zipped:
        name = next(n for n in zipped.namelist() if n.upper() == DETAIL)
        with zipped.open(name) as handle:
            for raw in handle:
                if raw[:2] in (b"98", b"99"):
                    yield raw.decode("latin-1").rstrip("\r\n")


# Census's own definitions of what its totals count, quoted from its Guide to Foreign Trade Statistics (GUIDE),
# section 2: each is the passage from its first words to its last, found in the page's text (guide_text).
GUIDE = "https://www.census.gov/foreign-trade/guide/sec2.html"
DEFINITIONS = {
    "customs_value": ("The Customs value is the value of imports as appraised",
                      "incurred in bringing the merchandise to the United States."),
    "cif_value": ("The C.I.F. (cost, insurance, and freight) value represents",
                  "and therefore excludes U.S. import duties."),
    "general_imports": ("\"General Imports\" measure the total physical arrivals",
                        "under Customs custody."),
    "imports_for_consumption": ("\"Imports for Consumption\" measure the total of merchandise",
                                "designate statistics compiled on this basis."),
    "country_of_origin": ("Country of origin for imports is the country where the merchandise",
                          "transactions are credited to the country of shipment."),
    "annual_revisions": ("Each June, not seasonally adjusted goods data is revised",
                         "are recompiled and published"),
    "low_value": ("Import low-value estimates are those transactions valued below $2000",
                  "Five-Digit Enduse Code '50030'."),
}


def guide_text(page):
    """The text of a Census guide page: tags, scripts and styles removed, entities read, spaces made single."""
    import html
    import re
    page = re.sub(r"(?s)<(script|style).*?</\1>", " ", page)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", page))).strip()


def definitions(text):
    """{name: quoted passage} of DEFINITIONS in a guide page's text; CensusError when a passage is not there, so
    the stored quotes are always Census's words."""
    out = {}
    for name, (first, last) in DEFINITIONS.items():
        start = text.rfind(first)
        end = text.find(last, start) if start >= 0 else -1
        if start < 0 or end < 0:
            raise CensusError("the guide no longer has the passage %r" % first)
        out[name] = text[start:end + len(last)]
    return out


# -- Import charges by country and 10-digit line, for freight by code ---------------------------------------------
#
# Every line of IMP_DETL.TXT gives, for general imports, the customs value (gen_val_yr), the import charges
# (gen_cha_yr: "the aggregate cost of all freight, insurance, and other charges (excluding U.S. import duties)
# incurred in bringing the merchandise from alongside the carrier at the port of exportation ... and placing it
# alongside the carrier at the first port of entry in the United States", the guide's definition) and the CIF value
# (gen_cif_yr, the two added). UN Comtrade's figures for US imports are these general imports at CIF, so one line's
# customs value over its CIF value is the FOB / CIF of that good from that country. `charge_lines` adds each
# country's lines up over districts, programs and rate provisions to one row per 10-digit number, chapters 98 and 99
# included, so a country's lines add up to its total in IMP_CTY.TXT (country_totals.csv's general_charges_usd).
# The years stored are those of TOTALS_YEARS, each the December file's year to date: 2023, the year of the trade by
# code, and 2025.
CHARGES_YEARS = TOTALS_YEARS
CHARGES_FILE = "charges_hts10.csv"
CHARGES_FIELDNAMES = ["partner", "year", "hts10", "customs_usd", "charges_usd", "cif_usd"]


def charge_lines(lines, countries, year, month=12):
    """[row of CHARGES_FIELDNAMES]: the year-to-date general imports of every 10-digit line from each country of
    `countries` ({Census code: iso3}) at customs value, import charges and CIF value, added up over districts,
    programs and rate provisions; two Census countries of one ISO code (Gaza and the West Bank) are added up. A line
    of another year or month, a short line, or a number not of 10 digits raises CensusError. A row whose three
    values are 0 is dropped. Sorted by partner and number."""
    sums = {}
    for number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        iso3 = countries.get(field(line, "cty_code"))
        if iso3 is None:
            continue
        if len(line) < DETAIL_GENERAL["gen_cif_yr"][1]:
            raise CensusError("line %d of %s has %d characters, fewer than the layout" % (number, DETAIL, len(line)))
        if (int(field(line, "year")), int(field(line, "month"))) != (year, month):
            raise CensusError("line %d is of %s-%s, not %d-%02d" % (number, field(line, "year"), field(line, "month"),
                                                                    year, month))
        code = field(line, "commodity")
        if len(code) != 10 or not code.isdigit():
            raise CensusError("line %d has number %r, not 10 digits" % (number, code))
        row = sums.setdefault((iso3, code), [0, 0, 0])
        row[0] += int(_cut(line, DETAIL_GENERAL, "gen_val_yr"))
        row[1] += int(_cut(line, DETAIL_GENERAL, "gen_cha_yr"))
        row[2] += int(_cut(line, DETAIL_GENERAL, "gen_cif_yr"))
    return [{"partner": iso3, "year": year, "hts10": code, "customs_usd": customs, "charges_usd": charges,
             "cif_usd": cif}
            for (iso3, code), (customs, charges, cif) in sorted(sums.items()) if customs or charges or cif]
