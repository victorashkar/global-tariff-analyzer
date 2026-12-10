"""UN Comtrade: US imports from one partner by 6-digit HS code, through the public preview API.

The preview needs no key and returns at most 500 records a call, so the codes are asked for in
batches. The US reports imports at customs value; `primaryValue` is that figure in dollars.
Only the totals are kept: all customs procedures (C00), all modes of transport (0), no second
partner (0).
"""
import hashlib
import json
import time

from . import http

PREVIEW = "https://comtradeapi.un.org/public/v1/preview/C/A/HS"
USA = 842
# Comtrade's numeric codes (ISO 3166 numeric) of the partners stored.
PARTNERS = {"CAN": 124, "MEX": 484, "CHN": 156}
BATCH = 450
LIMIT = 500
PAGE = "https://comtradeplus.un.org/TradeFlow"


def url(partner, year, codes):
    return "%s?reporterCode=%d&period=%d&partnerCode=%d&flowCode=M&cmdCode=%s" % (
        PREVIEW, USA, year, partner, ",".join(codes))


def parse(text):
    """[(hs6, value in dollars)] of one answer; FetchError when the API refused."""
    answer = json.loads(text)
    if "data" not in answer:
        raise http.FetchError("Comtrade answered without data: %s" % (answer.get("message") or answer))
    out = []
    for row in answer["data"]:
        if (row.get("customsCode") in ("C00", None) and row.get("motCode") in (0, None)
                and row.get("partner2Code") in (0, None) and len(str(row["cmdCode"])) == 6):
            out.append((str(row["cmdCode"]), float(row["primaryValue"])))
    return out


def _answer(address, cache, pause, waits, log):
    """Text of one answer, from the cache when an earlier run got it. The preview throttles hard (HTTP 429,
    then 403 for some minutes), so a refused call waits and tries again."""
    path = cache / (hashlib.sha1(address.encode()).hexdigest() + ".json") if cache else None
    if path is not None and path.exists():
        return path.read_text(encoding="utf-8")
    for wait in list(waits) + [None]:
        try:
            text = http.get_text(address, pause=pause, retries=0)
            parse(text)
            break
        except http.FetchError as exc:
            if wait is None or not any(code in str(exc) for code in ("429", "403", "quota")):
                raise
            log("  refused (%s); waiting %d s" % (str(exc)[-40:], wait))
            time.sleep(wait)
    if path is not None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return text


def fetch(iso3, year, codes, pause=5.0, log=print, cache=None, waits=(60, 120, 300, 600, 900, 900, 900)):
    """{hs6: dollars} of US imports from one partner, asking for `codes` in batches.
    A batch that reaches the preview's 500-record limit is asked again in halves."""
    found = {}
    pending = [sorted(codes)[i:i + BATCH] for i in range(0, len(codes), BATCH)]
    while pending:
        batch = pending.pop(0)
        rows = parse(_answer(url(PARTNERS[iso3], year, batch), cache, pause, waits, log))
        if len(rows) >= LIMIT:
            half = len(batch) // 2
            pending[:0] = [batch[:half], batch[half:]]
            continue
        found.update(rows)
        log("  %s %d: %s to %s, %d with trade" % (iso3, year, batch[0], batch[-1], len(rows)))
    return found
