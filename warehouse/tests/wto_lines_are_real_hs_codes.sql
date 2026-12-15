-- Every 6-digit code of a WTO notice's product list is a real HS code: some 8- or 10-digit line of the stored US
-- schedule (chapters 1 to 97) starts with it. The EU's CN and the US schedule both follow the HS to 6 digits, so a
-- code with no such line was misread from the notice. Any row is a failure.
select l.symbol, l.code, l.hs6
from {{ ref('stg_wto_notice_lines') }} as l
where not exists (
    select 1 from {{ ref('stg_tariff_lines') }} as t where substr(t.code, 1, 6) = l.hs6
)
