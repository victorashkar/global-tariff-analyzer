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
