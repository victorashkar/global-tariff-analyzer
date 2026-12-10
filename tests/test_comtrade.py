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
