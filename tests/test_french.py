import numpy as np

from tariffatlas.sources import french

INDUSTRIES = """This file was created
  Average Value Weighted Returns -- Daily
,NoDur,Durbl
20250401,   0.10,  -0.20
20250402,   0.30, -99.99
20250403,   0.50,   0.60

  Average Equal Weighted Returns -- Daily
,NoDur,Durbl
20250401,   9.00,   9.00
"""
FACTORS = """,Mkt-RF,SMB,HML,RF
20250402,   1.00, 0, 0, 0.02
20250403,  -1.00, 0, 0, 0.02
"""


def test_only_the_first_table_is_read_and_missing_codes_become_nan():
    dates, columns = french.parse_first_table(INDUSTRIES)
    assert list(dates) == [20250401, 20250402, 20250403]
    assert columns["NoDur"][2] == 0.5
    assert np.isnan(columns["Durbl"][1])


def test_market_return_adds_the_risk_free_rate_back_on_common_days():
    dates, columns, market = french.join(french.parse_first_table(INDUSTRIES),
                                         french.parse_first_table(FACTORS))
    assert list(dates) == [20250402, 20250403]
    assert np.allclose(market, [1.02, -0.98])
    assert list(columns["NoDur"]) == [0.3, 0.5]


class FakeResponse:
    def __init__(self, body):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return self.body


def zipped(text):
    import io
    import zipfile
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("file.CSV", text)
    return buffer.getvalue()


def test_a_fetch_keeps_the_raw_files_in_the_cache_and_the_cache_reads_back_the_same(tmp_path):
    bodies = {french.INDUSTRIES_URL: zipped(INDUSTRIES), french.FACTORS_URL: zipped(FACTORS)}
    cache = tmp_path / "french"
    assert french.cached(cache) is None
    fetched = french.fetch(cache=cache, opener=lambda request, timeout: FakeResponse(bodies[request.full_url]))
    assert sorted(p.name for p in cache.iterdir()) == ["12_Industry_Portfolios_daily_CSV.zip",
                                                       "F-F_Research_Data_Factors_daily_CSV.zip"]
    again = french.cached(cache)
    assert list(again[0]) == list(fetched[0]) and np.allclose(again[2], fetched[2])
    assert list(again[1]["NoDur"]) == list(fetched[1]["NoDur"])


def test_the_cache_is_ignored_by_git():
    from tariffatlas.paths import ROOT
    assert ".cache/" in (ROOT / ".gitignore").read_text().split()
