"""Start the app the way the README says and ask it for real pages over HTTP.

    python scripts/smoke_test.py                              starts the app itself on a free port
    python scripts/smoke_test.py --base http://127.0.0.1:5000  asks an app already running (the Docker container)

Exits with 1 and a message when the server does not start or a page is wrong.
"""
import argparse
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

SHIPMENT = urllib.parse.urlencode({"origin": "CHN", "price": "50000", "rate": "3%", "transport": "ocean"})
PASTED = urllib.parse.urlencode({"table": "origin,price,rate\nCHN,1000,Free\n"}).encode()
CHECKS = [
    ("/", None, "Tariffs by country"),
    ("/api/map?metric=mfn", None, '"countries"'),
    ("/api/flows?year=2025&base=2024", None, '"largest"'),
    ("/country/CHN?points=25", None, "Scenario: 25 points"),
    ("/country/CHN?list=9903.88.03", None, "Product-list part: heading"),
    ("/shipment?" + SHIPMENT, None, "$7,985.70"),
    ("/shipment?origin=CHN&price=50000&hts=8202.39.00.40", None, 'name="antidumping_case" value="A-570-900"'),
    ("/shipments?sample=1", None, "60 assessed, 0 not"),
    ("/shipments", PASTED, "1 assessed, 0 not"),
    ("/export/shipment.csv?" + SHIPMENT, None, "7985.70"),
    ("/origin", None, "meets the value rule"),
    ("/origin?agreement=USMCA&hts=0405.10&value=10000&materials=0401.40%2C+500%2C+cream", None,
     "Annex 4-A (a) excludes it"),
    ("/origin?" + urllib.parse.urlencode({"agreement": "USMCA", "hts": "8704.21.01", "value": "32000",
                                          "non_originating": "7000", "total_cost": "30000", "excluded_costs": "2000",
                                          "auto_vehicle": "light truck", "auto_purchases": "8400, 24.50, engine plant",
                                          "auto_technology_wages": "9", "auto_production_wages": "100",
                                          "auto_assembly": "1"}), None, "Labor value content: 30 + 9 + 5 = 44%"),
    ("/terms-of-trade", None, "The optimal tariff is"),
    ("/terms-of-trade?supply=4&demand=2&partner_demand=2&partner_pass_through=66.6667", None, "at most 82.0%"),
    ("/terms-of-trade?supply=4&demand=2&partner_demand=2&partner_pass_through=66.6667&punishment=200", None,
     "a yearly rate of at most 187.9%"),
    ("/static/punishment.js", None, "chart-marker"),
    ("/diversion/every-origin", None, "Largest losses"),
    ("/scenario", None, "How to use this page, in three steps"),
    ("/scenario?country=CHN&group=Textiles+and+Clothing&duty=20&country=VNM&group=Textiles+and+Clothing&duty=10",
     None, "Trade diverted to other origins"),
    ("/api/scenario?country=CHN&group=Textiles+and+Clothing&duty=20", None, "Every other origin"),
    ("/static/scenario.js", None, "scenario-guide"),
    ("/us-imports", None, "Recorded trade, not a model."),
    ("/markets", None, "Placebo dates: what luck looks like here"),
    ("/export/event-placebo.csv", None, "matched to each industry's own volatility,"),
    ("/markets", None, "Before signing: the 10 trading days before each action"),
    ("/export/event-tests.csv", None, "window,direction,industry,events,events_sharing_days"),
    ("/markets?industries=49", None, "196 averages of the 49 industries are tested"),
    ("/export/events.csv?industries=49", None, "Steel works"),
    ("/changes", None, "Chapter 99 headings</td><td>2026-12-01"),
    ("/export/changes.csv", None, "start_date,end_date,part,htsno,change,field")]


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def wait_until_up(server, base, seconds=30):
    for _ in range(seconds * 5):
        if server is not None and server.poll() is not None:
            raise SystemExit("the server stopped before answering")
        try:
            return urllib.request.urlopen(base + "/", timeout=5).close()
        except (urllib.error.URLError, ConnectionError):
            time.sleep(0.2)
    raise SystemExit("the server did not answer within %d seconds" % seconds)


def check(base):
    for url, body, expected in CHECKS:
        with urllib.request.urlopen(base + url, body, timeout=20) as response:
            if expected not in response.read().decode("utf-8"):
                raise SystemExit("%s does not contain %r" % (url, expected))
        print("ok", url.split("?")[0])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", help="address of an app already running, e.g. http://127.0.0.1:5000")
    parser.add_argument("--wait", type=int, default=30, help="seconds to wait for it to answer")
    arguments = parser.parse_args(argv)
    if arguments.base:
        base = arguments.base.rstrip("/")
        wait_until_up(None, base, arguments.wait)
        return check(base)
    port = free_port()
    base = "http://127.0.0.1:%d" % port
    server = subprocess.Popen([sys.executable, "-m", "tariffatlas", "--port", str(port)],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        wait_until_up(server, base, arguments.wait)
        check(base)
    finally:
        server.terminate()
        server.wait(timeout=10)


if __name__ == "__main__":
    main()
