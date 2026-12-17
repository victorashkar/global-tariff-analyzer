-- Each EU member's imports from the US by 8-digit line of the Combined Nomenclature in the year US exports are scored
-- on (Eurostat's Comext, dataset DS-045409, euros at the member's border; data/eurostat/imports_from_us_cn8.csv,
-- scripts/refresh.py eurostat_cn8): how each 6-digit code's trade divides between its lines, so that the EU's lists,
-- which print 8-digit lines, can be matched line by line instead of by 6-digit code.
select
    partner,
    cast(year as integer) as year,
    cn8,
    hs6,
    cast(value_eur as double) as value_eur
from {{ source('stored', 'eurostat_cn8') }}
