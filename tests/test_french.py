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


INDUSTRIES_49 = """  Average Value Weighted Returns -- Daily
,Agric,Steel
20250402,   2.00,  -3.00
20250403,  -0.50,   1.25
"""


def test_a_fetch_keeps_the_raw_files_in_the_cache_and_the_cache_reads_back_the_same(tmp_path):
    bodies = {french.INDUSTRIES_URL: zipped(INDUSTRIES), french.INDUSTRIES_49_URL: zipped(INDUSTRIES_49),
              french.FACTORS_URL: zipped(FACTORS)}
    asked = []

    def opener(request, timeout):
        asked.append(request.full_url)
        return FakeResponse(bodies[request.full_url])

    cache = tmp_path / "french"
    assert french.cached(cache) is None
    fetched = french.fetch(cache=cache, opener=opener)
    # One download of the factors serves both sets.
    assert asked == [french.FACTORS_URL, french.INDUSTRIES_URL, french.INDUSTRIES_49_URL]
    assert sorted(p.name for p in cache.iterdir()) == ["12_Industry_Portfolios_daily_CSV.zip",
                                                       "49_Industry_Portfolios_daily_CSV.zip",
                                                       "F-F_Research_Data_Factors_daily_CSV.zip"]
    again = french.cached(cache)
    assert sorted(again) == [12, 49]
    for size in (12, 49):
        assert list(again[size][0]) == list(fetched[size][0]) and np.allclose(again[size][2], fetched[size][2])
    assert list(again[12][1]["NoDur"]) == list(fetched[12][1]["NoDur"])
    # Both sets are joined to the same market return on the days both files have.
    assert list(fetched[49][0]) == [20250402, 20250403] and np.allclose(fetched[49][2], [1.02, -0.98])
    assert list(fetched[49][1]["Steel"]) == [-3.0, 1.25]
    # Without the 49-industry file the cache is not enough for a refresh of both sets.
    (cache / "49_Industry_Portfolios_daily_CSV.zip").unlink()
    assert french.cached(cache) is None and sorted(french.cached(cache, sets=(12,))) == [12]


def test_the_49_industries_have_a_name_each_and_split_the_12s_manufacturing():
    assert len(french.NAMES_49) == 49 and len(set(french.NAMES_49.values())) == 49
    assert french.NAMES_BY_SET == {12: french.NAMES, 49: french.NAMES_49}
    assert french.NAMES_49["Steel"] == "Steel works" and french.NAMES["Manuf"] == "Manufacturing"


def test_the_49_names_follow_the_cached_file_column_by_column():
    """Runs only where a refresh has left the 49-industry file in the ignored cache (not in CI)."""
    from tariffatlas.paths import CACHE
    path = CACHE / "french" / "49_Industry_Portfolios_daily_CSV.zip"
    if not path.exists():
        import pytest
        pytest.skip("no 49-industry file in .cache/french")
    _, columns = french.parse_first_table(french.unzip(path.read_bytes()))
    assert list(columns) == list(french.NAMES_49)


def test_the_cache_is_ignored_by_git():
    from tariffatlas.paths import ROOT
    assert ".cache/" in (ROOT / ".gitignore").read_text().split()
