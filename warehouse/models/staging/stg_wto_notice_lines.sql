-- One row per product line of the WTO notices against US goods (data/wto/notice_lines.csv): the EU's Combined
-- Nomenclature code of 8 digits and its 6-digit HS code, the code US exports are known by. extra_rate is the rate on
-- the line's own row, else the one rate of the notice's form sentence, null when the notice names none (EU/3).
select
    symbol,
    member,
    annex,
    code,
    hs6,
    cast(nullif(cast(extra_rate as varchar), '') as double) as extra_rate
from {{ source('stored', 'wto_notice_lines') }}
