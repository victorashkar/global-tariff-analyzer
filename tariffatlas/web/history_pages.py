"""What changed in the stored schedule between two dates, from the dated history in data/history/."""
import io
import zipfile

from flask import Blueprint, Response, abort, render_template, request, send_file

from .. import history
from ..paths import DATA, ROOT
from .csvfile import csv_response

SHOWN = 300
FEDERAL_REGISTER = "https://www.federalregister.gov/d/"
# The Tableau extract of the history and its workbook, written by scripts/refresh.py (scripts/tableau_extract.py).
TABLEAU = DATA / "tableau"
TABLEAU_FILES = {"tariff_history.hyper": "application/octet-stream", "tariff_history.twb": "application/xml"}
# The Power BI project (powerbi/) and the CSV files its model reads, written by scripts/warehouse.py. The download
# keeps the repository's layout, so that the model's DataFolder parameter is the unpacked data folder.
POWERBI = ROOT / "powerbi"
POWERBI_ZIP = "tariff_history_powerbi.zip"
POWERBI_DATA = [DATA / "powerbi", DATA / "history" / "scenario_list_coverage.csv",
                DATA / "history" / "list_pair_overlap.csv", DATA / "history" / "list_triple_overlap.csv",
                DATA / "history" / "list_set_overlap.csv", DATA / "history" / "list_set_rates.csv",
                DATA / "history" / "usmca_claimed_share_recent.csv", DATA / "history" / "partner_measures_on_us.csv",
                DATA / "history" / "bound_rates_by_group.csv"]
PART_NAMES = {"chapter 99": "Chapter 99 headings", "ordinary": "Ordinary rates, chapters 1 to 97"}


def document_links(store, numbers):
    """[(number, title, url)] of the Federal Register documents named, from the stored copies where there are."""
    out = []
    for number in numbers:
        stored = store.documents.get(number, {})
        out.append((number, stored.get("title", ""), stored.get("html_url") or FEDERAL_REGISTER + number))
    return out


def history_pages(store):
    pages = Blueprint("history", __name__)

    def read_dates(args):
        """(start, end); blank fields mean the first and the last recorded date."""
        dates = store.history.dates()
        if not dates:
            raise history.DateError("No history is stored yet. Run scripts/refresh.py to record one.")
        start = history.read_date(args["start"], "first date") if args.get("start") else dates[0]
        end = history.read_date(args["end"], "second date") if args.get("end") else dates[-1]
        return start, end

    def compare(args):
        start, end = read_dates(args)
        return start, end, store.history.changes_between(start, end)

    @pages.get("/changes")
    def page():
        error, start, end, changes = None, None, None, []
        try:
            start, end, changes = compare(request.args)
        except history.DateError as exc:
            error = str(exc)
            dates = store.history.dates()
            if dates:
                start, end, changes = dates[0], dates[-1], store.history.changes_between(dates[0], dates[-1])
        parts = [{"part": part, "name": name, "dates": store.history.dates(part), "first": store.history.first(part),
                  "compared": start is not None and store.history.compared(part, start),
                  "count": sum(c.part == part for c in changes)} for part, name in PART_NAMES.items()]
        kinds = {}
        for change in changes:
            kinds[change.change] = kinds.get(change.change, 0) + 1
        return render_template("changes.html", start=start, end=end, changes=changes[:SHOWN], total=len(changes),
                               shown=SHOWN, kinds=kinds, parts=parts, error=error,
                               tableau=(TABLEAU / "tariff_history.hyper").exists(),
                               powerbi=(POWERBI / "TariffHistory.pbip").exists(),
                               links={c.documents: document_links(store, c.document_numbers) for c in changes[:SHOWN]})

    @pages.get("/export/changes.csv")
    def export():
        try:
            start, end, changes = compare(request.args)
        except history.DateError as exc:
            return Response(str(exc), status=400, mimetype="text/plain")
        rows = [[start, end, *c.row(), " ".join(url for _, _, url in document_links(store, c.document_numbers))]
                for c in changes]
        return csv_response("changes_%s_%s.csv" % (start, end), ["start_date", "end_date", *history.COLUMNS,
                                                                "document_urls"], rows)

    @pages.get("/download/" + POWERBI_ZIP)
    def powerbi_project():
        if not (POWERBI / "TariffHistory.pbip").exists():
            abort(404)
        return send_file(io.BytesIO(powerbi_zip()), mimetype="application/zip", as_attachment=True,
                         download_name=POWERBI_ZIP)

    @pages.get("/download/<name>")
    def tableau_file(name):
        if name not in TABLEAU_FILES or not (TABLEAU / name).exists():
            abort(404)
        return send_file(TABLEAU / name, mimetype=TABLEAU_FILES[name], as_attachment=True, download_name=name)

    return pages


def powerbi_files():
    """[(path in the zip, file)] of the Power BI project and the CSV files its model reads, in a fixed order."""
    files = sorted(p for p in POWERBI.rglob("*") if p.is_file() and ".pbi" not in p.parts)
    for place in POWERBI_DATA:
        files += sorted(place.glob("*.csv")) if place.is_dir() else [place]
    return [(path.relative_to(ROOT).as_posix(), path) for path in files if path.exists()]


def powerbi_zip():
    """The zip of powerbi_files(), with a fixed date on every entry so that the same files give the same bytes."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, path in powerbi_files():
            entry = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(entry, path.read_bytes())
    return out.getvalue()
