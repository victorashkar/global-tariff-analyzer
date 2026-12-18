-- US exports to each EU member by 8-digit Schedule B line in the year US exports are scored on (Census's December
-- export file, year to date, domestic and foreign goods, FOB at the US port; data/census/exports_sb8.csv, scripts/
-- refresh.py census_exports_sb8): how each 6-digit code's exports divide between Schedule B's lines, the US side of
-- the split that stg_eurostat_cn8 gives on the EU side.
select
    partner,
    cast(year as integer) as year,
    sb8,
    hs6,
    cast(value_usd as bigint) as value_usd
from {{ source('stored', 'census_exports_sb8') }}
