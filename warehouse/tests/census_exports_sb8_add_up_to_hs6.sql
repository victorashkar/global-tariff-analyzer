-- Every EU member's Schedule B lines add up to Census's 6-digit export total of their code, to the dollar, and no code
-- is on one side only: a line lost or a value cut when the 8-digit file was written shows here.
with lines as (
    select partner, year, hs6, sum(value_usd) as value_usd
    from {{ ref('stg_census_exports_sb8') }}
    group by partner, year, hs6
)

select
    coalesce(l.partner, c.partner) as partner,
    coalesce(l.hs6, c.hs6) as hs6,
    l.value_usd as lines_usd,
    c.value_usd as code_usd
from lines as l
full outer join {{ ref('stg_census_exports_hs6') }} as c
    on c.partner = l.partner and c.year = l.year and c.hs6 = l.hs6
where l.value_usd is null or c.value_usd is null or l.value_usd <> c.value_usd
