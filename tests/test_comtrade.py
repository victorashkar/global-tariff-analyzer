"""UN Comtrade preview answers, read offline.

tests/data/comtrade_answer.json holds two records copied unchanged from a real answer (US imports from
Canada in 2023, codes 010121 and 070999); the values below were read off the file by hand.
"""
import json
from pathlib import Path

import pytest

from tariffatlas.sources import comtrade, http

ANSWER = Path(__file__).resolve().parent / "data" / "comtrade_answer.json"


def test_an_answer_gives_each_code_and_its_value():
    assert comtrade.parse(ANSWER.read_text()) == [("010121", 3798129.0), ("070999", 8301967.0)]


def test_breakdowns_are_not_counted_twice():
    """A row by mode of transport (motCode not 0) repeats part of the total; it is dropped."""
    answer = json.loads(ANSWER.read_text())
    answer["data"].append(dict(answer["data"][0], motCode=2100))
    assert len(comtrade.parse(json.dumps(answer))) == 2


def test_a_refusal_is_a_fetch_error():
    with pytest.raises(http.FetchError):
        comtrade.parse('{"statusCode": 403, "message": "Out of call volume quota."}')


def test_the_url_asks_for_us_imports_from_one_partner():
    address = comtrade.url(comtrade.PARTNERS["CAN"], 2023, ["270900", "271111"])
    assert "reporterCode=842" in address and "partnerCode=124" in address and "flowCode=M" in address
    assert address.endswith("cmdCode=270900,271111")


def test_a_cached_answer_is_not_fetched_again(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(http, "get_text", lambda address, **kw: calls.append(address) or ANSWER.read_text())
    for _ in range(2):
        found = comtrade.fetch("CAN", 2023, ["010121", "070999"], pause=0, log=lambda *a: None, cache=tmp_path)
    assert found == {"010121": 3798129.0, "070999": 8301967.0} and len(calls) == 1


def test_each_code_keeps_its_net_weight_and_its_quantity_with_the_unit_code():
    """Read off the stored answer by hand: horses (010121), 797 head counted as items (unit code 5, "u") and
    48,389.854 kg (estimated by Comtrade: isNetWgtEstimated true); other vegetables (070999), 4,157,228 kg, reported in
    kilograms (unit code 8, isNetWgtEstimated false)."""
    assert comtrade.records(ANSWER.read_text()) == [
        {"hs6": "010121", "value_usd": 3798129.0, "net_wgt_kg": 48389.854, "net_wgt_estimated": True, "qty": 797.0,
         "qty_unit_code": 5},
        {"hs6": "070999", "value_usd": 8301967.0, "net_wgt_kg": 4157228.0, "net_wgt_estimated": False,
         "qty": 4157228.0, "qty_unit_code": 8}]
    assert comtrade.QUANTITY_UNITS[5] == "u" and comtrade.QUANTITY_UNITS[8] == "kg"


def test_a_code_without_weight_or_unit_keeps_them_unknown():
    answer = json.loads(ANSWER.read_text())
    answer["data"] = [dict(answer["data"][0], netWgt=None, isNetWgtEstimated=None, qty=None, qtyUnitCode=None)]
    assert comtrade.records(json.dumps(answer))[0] == {"hs6": "010121", "value_usd": 3798129.0, "net_wgt_kg": None,
                                                        "net_wgt_estimated": False, "qty": None, "qty_unit_code": -1}


# tests/data/comtrade_chapter99_answer.json is a real answer, unchanged: US imports from Singapore (702) in 2023
# under Comtrade's chapter 99, "commodities not specified according to kind". Its one row reads primaryValue
# 6702042016.0, cmdCode "99", customsCode C00, motCode 0, partner2Code 0.
CHAPTER99 = Path(__file__).resolve().parent / "data" / "comtrade_chapter99_answer.json"


def test_the_chapter_99_answer_gives_its_total_in_dollars():
    assert comtrade.chapter_total(CHAPTER99.read_text()) == 6702042016.0


def test_no_row_for_chapter_99_is_no_such_trade_and_a_breakdown_is_not_added():
    answer = json.loads(CHAPTER99.read_text())
    answer["data"].append(dict(answer["data"][0], motCode=2100, primaryValue=1.0))
    assert comtrade.chapter_total(json.dumps(answer)) == 6702042016.0
    assert comtrade.chapter_total('{"elapsedTime": "0.01 secs", "count": 0, "data": [], "error": ""}') == 0.0
    with pytest.raises(http.FetchError):
        comtrade.chapter_total('{"statusCode": 403, "message": "Out of call volume quota."}')


def test_chapter_99_is_one_cached_call_per_partner(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(http, "get_text", lambda address, **kw: calls.append(address) or CHAPTER99.read_text())
    for _ in range(2):
        assert comtrade.fetch_unspecified(702, 2023, pause=0, cache=tmp_path) == 6702042016.0
    assert calls == ["https://comtradeapi.un.org/public/v1/preview/C/A/HS?reporterCode=842&period=2023"
                     "&partnerCode=702&flowCode=M&cmdCode=99"]
