"""The steps of the trade refresh without Airflow: partner codes, one partner's fetch, retries, the merge.

Answers come from tests/data/comtrade_answer.json (two records of a real answer, US imports from Canada in 2023:
010121 at $3,798,129 and 070999 at $8,301,967) and tests/data/comtrade_partner_areas.json (twelve entries copied
unchanged from Comtrade's reference list of partner areas). Counts and waits below are worked out by hand.
"""
import csv
import json
from pathlib import Path

import pytest

from tariffatlas import trade_refresh
from tariffatlas.sources import comtrade, http

TESTS = Path(__file__).resolve().parent
ANSWER = (TESTS / "data" / "comtrade_answer.json").read_text()
AREAS = (TESTS / "data" / "comtrade_partner_areas.json").read_text()
# The stored answer's two codes, with the net weight in kg and the quantity in Comtrade's unit (5 items, 8 kg).
CANADA = [{"partner": "CAN", "year": "2023", "hs6": "010121", "value_usd": "3798129", "net_wgt_kg": "48389.854",
           "qty": "797", "qty_unit_code": "5"},
          {"partner": "CAN", "year": "2023", "hs6": "070999", "value_usd": "8301967", "net_wgt_kg": "4157228",
           "qty": "4157228", "qty_unit_code": "8"}]
THROTTLED = "https://comtradeapi.un.org/... could not be read (HTTP 429)"


def rows(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


@pytest.fixture
def data(tmp_path):
    """A data folder with two stored 6-digit codes (one batch) and three partners, one without a code."""
    folder = tmp_path / "data"
    (folder / "hts").mkdir(parents=True)
    (folder / "comtrade").mkdir()
    (folder / "hts" / "chapters.jsonl").write_text('{"htsno": "0101.21.00"}\n{"htsno": "0709.99.10"}\n'
                                                   '{"htsno": "0101"}\n')
    (folder / "comtrade" / "partner_codes.csv").write_text(
        "iso3,partner_code,comtrade_name\nCAN,124,Canada\nMEX,484,Mexico\nVIR,,\n")
    return folder


class Comtrade:
    """A fake http.get_text: the stored answer, after `refusals` refusals per partner code."""

    def __init__(self, refusals):
        self.refusals, self.calls = dict(refusals), []

    def __call__(self, address, **kwargs):
        self.calls.append(address)
        code = int(address.split("partnerCode=")[1].split("&")[0])
        if self.refusals.get(code, 0):
            self.refusals[code] -= 1
            raise http.FetchError(THROTTLED)
        return ANSWER


def test_partner_codes_follow_the_codes_trade_is_recorded_under():
    registry = [{"iso3": iso3, "numeric": numeric} for iso3, numeric in
                [("CAN", "124"), ("FRA", "250"), ("IND", "356"), ("TWN", "158"), ("VIR", "850"), ("USA", "840")]]
    codes = {r["iso3"]: r["partner_code"] for r in comtrade.partner_codes(AREAS, registry)}
    # France: 250 (metropolitan) and 251 (with Monaco) are both current; trade is under 251. India: 356 ended
    # in 1974. Taiwan: recorded as 490, Other Asia nes. The Virgin Islands' only code ended in 1980. No USA.
    assert codes == {"CAN": 124, "FRA": 251, "IND": 699, "TWN": 490, "VIR": ""}


def test_the_stored_partner_list_has_every_place_but_the_us():
    stored = rows(Path(__file__).resolve().parent.parent / "data" / "comtrade" / "partner_codes.csv")
    with (Path(__file__).resolve().parent.parent / "data" / "countries.csv").open() as handle:
        places = {r["iso3"] for r in csv.DictReader(handle)}
    assert {r["iso3"] for r in stored} == places - {"USA"}
    assert {r["iso3"]: r["partner_code"] for r in stored if r["iso3"] in ("CAN", "MEX", "CHN")} == \
        {iso3: str(code) for iso3, code in comtrade.PARTNERS.items()}


def test_one_partner_is_written_to_its_own_file(data, tmp_path, monkeypatch):
    monkeypatch.setattr(http, "get_text", Comtrade({}))
    assert trade_refresh.fetch_partner("CAN", 124, data, cache=tmp_path / "cache", pause=0, log=lambda *a: None) == 2
    assert rows(data / "comtrade" / "partners" / "CAN.csv") == CANADA


def test_a_refusal_fails_the_try_at_once_and_leaves_its_reason(data, tmp_path, monkeypatch):
    fake = Comtrade({124: 1})
    monkeypatch.setattr(http, "get_text", fake)
    with pytest.raises(trade_refresh.Refused):
        trade_refresh.fetch_partner("CAN", 124, data, cache=tmp_path / "cache", pause=0, log=lambda *a: None)
    folder = data / "comtrade" / "partners"
    assert len(fake.calls) == 1 and not (folder / "CAN.csv").exists()
    assert (folder / "CAN.failed.txt").read_text().strip() == THROTTLED
    trade_refresh.fetch_partner("CAN", 124, data, cache=tmp_path / "cache", pause=0, log=lambda *a: None)
    assert not (folder / "CAN.failed.txt").exists()


def test_a_partner_without_a_code_is_unusable_not_refused(data, monkeypatch):
    monkeypatch.setattr(http, "get_text", Comtrade({}))
    with pytest.raises(trade_refresh.Unusable):
        trade_refresh.fetch_partner("VIR", None, data, pause=0, log=lambda *a: None)


def test_the_wait_doubles_up_to_thirty_minutes():
    # 120 s, then 240, 480, 960; 1,920 would pass the 1,800 s cap, so the last two wait 1,800.
    assert trade_refresh.waits() == [120, 240, 480, 960, 1800, 1800]


def test_one_refusal_then_success_is_one_retry(data, tmp_path, monkeypatch):
    fake, slept = Comtrade({124: 1}), []
    monkeypatch.setattr(http, "get_text", fake)
    trade_refresh.with_retries(
        lambda: trade_refresh.fetch_partner("CAN", 124, data, cache=tmp_path / "c", pause=0, log=lambda *a: None),
        sleep=slept.append, log=lambda *a: None)
    assert len(fake.calls) == 2 and slept == [120]
    assert rows(data / "comtrade" / "partners" / "CAN.csv") == CANADA


def test_a_retry_only_asks_for_the_batches_still_missing(data, tmp_path, monkeypatch):
    """Three codes in batches of two: the first batch is answered, the second refused. The retry finds the
    first in the cache and asks only for the second: 3 calls in all, not 4."""
    (data / "hts" / "chapters.jsonl").write_text(
        '{"htsno": "0101.21.00"}\n{"htsno": "0709.99.10"}\n{"htsno": "0901.11.00"}\n')
    monkeypatch.setattr(comtrade, "BATCH", 2)
    calls = []

    def answer(address, **kwargs):
        calls.append(address)
        if address.endswith("cmdCode=090111") and len(calls) == 2:
            raise http.FetchError(THROTTLED)
        return ANSWER if "010121" in address else '{"count": 0, "data": []}'

    monkeypatch.setattr(http, "get_text", answer)
    trade_refresh.with_retries(
        lambda: trade_refresh.fetch_partner("CAN", 124, data, cache=tmp_path / "c", pause=0, log=lambda *a: None),
        sleep=lambda s: None, log=lambda *a: None)
    assert [c.rsplit("=", 1)[1] for c in calls] == ["010121,070999", "090111", "090111"]


def test_without_airflow_every_partner_is_tried_and_the_failures_become_gaps(data, tmp_path, monkeypatch):
    """CAN is refused once, MEX every time, VIR has no code. MEX: 1 try + 6 retries = 7 calls and six waits
    of 120 + 240 + 480 + 960 + 1,800 + 1,800 = 5,400 s; CAN: 2 calls and one wait of 120 s; VIR: no call."""
    fake, slept = Comtrade({124: 1, 484: 99}), []
    monkeypatch.setattr(http, "get_text", fake)
    entry = trade_refresh.refresh(data, cache=tmp_path / "c", sleep=slept.append, pause=0, log=lambda *a: None)
    assert len(fake.calls) == 9 and sum(slept) == 120 + 5400
    assert rows(data / "comtrade" / "us_imports_hs6.csv") == CANADA
    assert rows(data / "comtrade" / "gaps.csv") == [
        {"partner": "MEX", "partner_code": "484", "reason": THROTTLED},
        {"partner": "VIR", "partner_code": "", "reason": "Comtrade's reference list has no current partner code for VIR"}]
    assert (entry["partners_asked"], entry["partners"], entry["gaps"], entry["records"], entry["codes_asked"]) == \
        (3, ["CAN"], 2, 2, 2)
    assert json.loads((data / "manifest.json").read_text())["comtrade"] == entry


def test_fetching_some_partners_keeps_the_stored_answers_of_the_others(data, tmp_path, monkeypatch):
    folder = data / "comtrade" / "partners"
    folder.mkdir()
    (folder / "MEX.csv").write_text("partner,year,hs6,value_usd\nMEX,2023,010121,5\n")
    fake = Comtrade({})
    monkeypatch.setattr(http, "get_text", fake)
    entry = trade_refresh.refresh(data, cache=tmp_path / "c", only={"CAN"}, pause=0, log=lambda *a: None)
    assert len(fake.calls) == 1 and entry["partners"] == ["CAN", "MEX"] and entry["partners_asked"] == 3
    assert rows(data / "comtrade" / "gaps.csv") == [{"partner": "VIR", "partner_code": "", "reason": "not fetched yet"}]


def test_a_stored_answer_of_another_year_is_a_gap(data):
    folder = data / "comtrade" / "partners"
    folder.mkdir()
    (folder / "CAN.csv").write_text("partner,year,hs6,value_usd\nCAN,2023,010121,3798129\n")
    (folder / "MEX.csv").write_text("partner,year,hs6,value_usd\nMEX,2022,010121,1\n")
    written, got, gaps = trade_refresh.merge(data, [("CAN", 124), ("MEX", 484)])
    assert (written, got) == (1, ["CAN"]) and gaps[0]["reason"] == "the stored answer is for another year"


def test_the_merge_refuses_to_replace_the_file_when_no_partner_came(data):
    (data / "comtrade" / "us_imports_hs6.csv").write_text("kept\n")
    with pytest.raises(http.FetchError):
        trade_refresh.merge(data, [("CAN", 124)])
    assert (data / "comtrade" / "us_imports_hs6.csv").read_text() == "kept\n"


ASKED = "https://comtradeapi.un.org/public/v1/preview/C/A/HS?reporterCode=842&period=2023&partnerCode=%d" \
        "&flowCode=M&cmdCode=010121,070999"


def test_a_second_run_over_the_same_cache_asks_only_for_the_partner_that_failed(data, tmp_path, monkeypatch):
    """What a container that stopped and started again does. Both runs share one cache folder (the Docker
    volume). Two stored codes are one batch, so a partner is one address.

    First run: CAN answers at once (1 call); MEX is refused on every try, 1 + 6 retries = 7 calls; VIR has no
    code and makes no call. Second run, with Comtrade answering again: CAN's answer is in the cache, so the only
    call is MEX's, once. 8 calls, then 1."""
    cache, quiet = tmp_path / "volume", (lambda *a: None)
    first = Comtrade({484: 99})
    monkeypatch.setattr(http, "get_text", first)
    trade_refresh.refresh(data, cache=cache, sleep=quiet, pause=0, log=quiet)
    assert first.calls == [ASKED % 124] + [ASKED % 484] * 7
    assert [r["partner"] for r in rows(data / "comtrade" / "gaps.csv")] == ["MEX", "VIR"]
    assert len(list(cache.glob("*.json"))) == 1

    second = Comtrade({})
    monkeypatch.setattr(http, "get_text", second)
    entry = trade_refresh.refresh(data, cache=cache, sleep=quiet, pause=0, log=quiet)
    assert second.calls == [ASKED % 484]
    assert (entry["partners"], entry["gaps"]) == (["CAN", "MEX"], 1)
    assert rows(data / "comtrade" / "gaps.csv") == [
        {"partner": "VIR", "partner_code": "", "reason": "Comtrade's reference list has no current partner code for VIR"}]
    assert rows(data / "comtrade" / "partners" / "MEX.csv") == [dict(r, partner="MEX") for r in CANADA]


def test_the_pause_retries_and_cache_come_from_the_environment_with_the_old_values_by_default(tmp_path):
    assert trade_refresh.settings({}, tmp_path) == trade_refresh.settings({"TRADE_PAUSE": "", "TRADE_RETRIES": " "},
                                                                          tmp_path) == {
        "pause": 5.0, "retries": 6, "retry_delay": 120, "max_retry_delay": 1800, "cache": tmp_path / ".cache" / "comtrade"}
    found = trade_refresh.settings({"TRADE_PAUSE": "2.5", "TRADE_RETRIES": "10", "TRADE_RETRY_DELAY": "300",
                                    "TRADE_MAX_RETRY_DELAY": "3600", "TRADE_CACHE_DIR": "/cache/comtrade"}, tmp_path)
    assert found == {"pause": 2.5, "retries": 10, "retry_delay": 300, "max_retry_delay": 3600,
                     "cache": Path("/cache/comtrade")}
    # Ten retries from 300 s doubling to a cap of 3,600: 300, 600, 1,200, 2,400, then 3,600 six times.
    assert trade_refresh.waits(found["retries"], found["retry_delay"], found["max_retry_delay"]) == \
        [300, 600, 1200, 2400] + [3600] * 6


@pytest.mark.parametrize("name, value", [("TRADE_RETRIES", "six"), ("TRADE_RETRIES", "2.5"), ("TRADE_PAUSE", "-1")])
def test_a_setting_that_is_not_a_usable_number_stops_before_the_run(tmp_path, name, value):
    with pytest.raises(ValueError, match=name):
        trade_refresh.settings({name: value}, tmp_path)


STORED = TESTS.parent / "data"


def test_the_coverage_report_sets_each_partners_codes_against_its_imf_total(tmp_path):
    """Canada and Germany from the stored files, worked by hand.

    Canada: 4,581 codes adding up to $409,556,773,847 in 2023; the IMF records $421,096,201,172, so the codes
    cover 409,556,773,847 / 421,096,201,172 = 0.9726, 2.7% short (goods under chapter 98, such as US goods
    returned, are not among the codes asked). Germany: 4,215 codes, $152,742,297,716 of $159,720,263,738 = 0.9563,
    4.4% short. Both are within 5%, so neither is flagged; at 3% Germany is. In 2025 Canada is the 2nd largest
    partner and Germany the 6th (Mexico, Canada, China, Taiwan, Vietnam, Germany)."""
    data = tmp_path / "data"
    (data / "comtrade").mkdir(parents=True)
    (data / "imf").mkdir()
    (data / "imf" / "us_imports.csv").write_bytes((STORED / "imf" / "us_imports.csv").read_bytes())
    kept = [r for r in rows(STORED / "comtrade" / "us_imports_hs6.csv") if r["partner"] in ("DEU", "CAN")]
    trade_refresh._write(data / "comtrade" / "us_imports_hs6.csv", kept, trade_refresh.FIELDS)

    report = trade_refresh.coverage_report(data)
    assert [{k: str(v) for k, v in r.items()} for r in report] == rows(data / "comtrade" / "coverage_report.csv") == [
        {"rank": "2", "partner": "CAN", "year": "2023", "codes": "4581", "comtrade_usd": "409556773847",
         "imf_usd": "421096201172", "share": "0.9726", "flagged": "no", "note": ""},
        {"rank": "6", "partner": "DEU", "year": "2023", "codes": "4215", "comtrade_usd": "152742297716",
         "imf_usd": "159720263738", "share": "0.9563", "flagged": "no", "note": ""}]
    tighter = trade_refresh.coverage_report(data, tolerance=0.03)
    assert [(r["partner"], r["flagged"]) for r in tighter] == [("CAN", "no"), ("DEU", "yes")]


def test_partners_are_chosen_in_import_order_from_the_environment():
    """Imports by hand: B 30, A 20, C 10, D none (so last)."""
    asked = [("AAA", 1), ("BBB", 2), ("CCC", 3), ("DDD", 4)]
    imports = {"AAA": 20.0, "BBB": 30.0, "CCC": 10.0}
    assert trade_refresh.choose(asked, imports, {}) == [("BBB", 2), ("AAA", 1), ("CCC", 3), ("DDD", 4)]
    assert trade_refresh.choose(asked, imports, {"TRADE_TOP_N": "2", "TRADE_PARTNERS": ""}) == [("BBB", 2), ("AAA", 1)]
    assert trade_refresh.choose(asked, imports, {"TRADE_PARTNERS": "ddd,ccc"}) == [("CCC", 3), ("DDD", 4)]
    assert trade_refresh.choose(asked, imports, {"TRADE_TOP_N": "1", "TRADE_PARTNERS": "CCC"}) == [("BBB", 2), ("CCC", 3)]
    with pytest.raises(ValueError, match="TRADE_TOP_N"):
        trade_refresh.choose(asked, imports, {"TRADE_TOP_N": "forty"})
    with pytest.raises(ValueError, match="TRADE_TOP_N"):
        trade_refresh.choose(asked, imports, {"TRADE_TOP_N": "0"})
    with pytest.raises(ValueError, match="XXX"):
        trade_refresh.choose(asked, imports, {"TRADE_PARTNERS": "AAA,XXX"})
