"""Keep shipment versions in a SharePoint document library, and find the ones today's schedule has changed.

    python scripts/sharepoint_library.py publish "<shipment page link>" --entry-date 2026-12-14
    python scripts/sharepoint_library.py changed [--no-write]
    python scripts/sharepoint_library.py publish-origin "<origin page link>" --entry-date 2026-12-14

publish takes the link of the shipment page (or just its query). When the link holds a kept version (its `kept` and
`kept_on`), that version is published; otherwise the inputs on the page, on the date in `kept_on` or else the
latest stored data date. Its Excel workbook and PowerPoint brief go to the library with the columns of
sharepoint/provisioning.xml filled in.

changed reads the library back, works every kept version out again on today's stored data and prints the ones
whose total would change, or for which the stored schedule records a change since it was kept that can move it.
It also flags a version whose AD/CVD deposit was worked out on the all-others (or country-wide) rate where the
order now gives the chosen company a rate of its own that differs. Unless --no-write, it sets the 'Changed since
kept' and 'What changed' columns of their files, and the 'Deposit rate' column of the flagged ones, each only where
the file does not already say so.

publish-origin takes the link of the origin page (or its query) and publishes its origin workbook and brief, on the
date in `kept_on` or else the latest stored data date; for goods put up in a set, the 'Set origin' and 'Set goods'
columns record whether each good's origin was traced through its own rule or typed. changed leaves these files alone.

All three need four environment variables, and do nothing without them:

    SHAREPOINT_TENANT_ID         the Entra ID tenant (directory) id
    SHAREPOINT_CLIENT_ID         the app registration's application (client) id
    SHAREPOINT_CERTIFICATE_PATH  a PEM file with the app's certificate and its private key
    SHAREPOINT_LIBRARY_URL       the library's address, e.g. https://<tenant>.sharepoint.com/sites/<site>/<library>

Never run against a real tenant: tests run it against a fake Graph transport.
"""
import argparse
import datetime
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tariffatlas.customs import sharepoint  # noqa: E402
from tariffatlas.customs.reading import ReadingError  # noqa: E402

NOT_SET = ("SharePoint is not set up (no %s), so kept versions stay in the shipment page's link. "
           "See the docstring of scripts/sharepoint_library.py." % ", ".join(sharepoint.ENVIRONMENT.values()))


def main(argv=None, environ=None, send=sharepoint.urllib_send, store=None, out=sys.stdout,
         credential=None):
    """The exit code: 0 done, 1 the link could not be published, 2 SharePoint not set up. send and credential are
    for tests; by default requests go out with urllib and sign in with the certificate."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    publish = commands.add_parser("publish", help="publish one kept version")
    publish.add_argument("link", help="the shipment page's link, or its query")
    publish.add_argument("--entry-date", required=True, type=datetime.date.fromisoformat,
                         help="the date the goods are, or are to be, entered (YYYY-MM-DD)")
    origin = commands.add_parser("publish-origin", help="publish one origin check (a good, or goods put up in a set)")
    origin.add_argument("link", help="the origin page's link, or its query")
    origin.add_argument("--entry-date", required=True, type=datetime.date.fromisoformat,
                        help="the date the goods are, or are to be, entered (YYYY-MM-DD)")
    changed = commands.add_parser("changed", help="list the kept versions today's stored schedule changes")
    changed.add_argument("--no-write", action="store_true", help="only print; leave the library's columns alone")
    args = parser.parse_args(argv)
    try:
        settings = sharepoint.Settings.from_environment(os.environ if environ is None else environ)
    except sharepoint.SettingsError as exc:
        print(exc, file=out)
        return 2
    if settings is None:
        print(NOT_SET, file=out)
        return 2
    if store is None:
        from tariffatlas.store import default_store
        store = default_store()
    library = sharepoint.Library(settings, send, credential)
    if args.command == "publish":
        dates = store.history.dates()
        try:
            version = sharepoint.kept_from_link(args.link, dates[-1] if dates else None)
            published = library.publish(store, version, args.entry_date)
        except (ValueError, ReadingError) as exc:
            print(exc, file=out)
            return 1
        print("Kept version %s, worked out on the schedule of %s:" % (version.id, version.kept_on), file=out)
        for name, item in published:
            print("  %s  %s" % (name, item.get("webUrl", "")), file=out)
        return 0
    if args.command == "publish-origin":
        from urllib.parse import parse_qsl, urlencode, urlsplit
        query = urlsplit(args.link).query if "?" in args.link else args.link
        pairs = parse_qsl(query, keep_blank_values=True)
        kept_on = dict(pairs).get("kept_on")
        dates = store.history.dates()
        day = datetime.date.fromisoformat(kept_on) if kept_on else (dates[-1] if dates else datetime.date.today())
        version = sharepoint.OriginVersion(urlencode([(k, v) for k, v in pairs if k != "kept_on"]), day)
        try:
            published = library.publish_origin(store, version, args.entry_date)
        except ValueError as exc:
            print(exc, file=out)
            return 1
        print("Origin check %s, worked out on the data of %s:" % (version.id, version.kept_on), file=out)
        for name, item in published:
            print("  %s  %s" % (name, item.get("webUrl", "")), file=out)
        return 0
    reviews = library.review(store, write=not args.no_write)
    changed = [r for r in reviews if r.changed]
    print("%d kept versions, %d changed since kept." % (len(reviews), len(changed)), file=out)
    for review in changed:
        print("%s  %s %s  kept on %s: %s" % (review.version_id, review.origin, review.hts or "-", review.kept_on,
                                            review.note), file=out)
        for line in (review.deposit or "").splitlines():
            print("    Deposit rate: %s" % line, file=out)
        for item in review.items:
            print("    %s" % (item["url"] or item["name"]), file=out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
