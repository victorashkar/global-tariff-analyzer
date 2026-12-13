-- The 10-digit lines of int_vehicles_wood_lines add up to Census's 6-digit totals (stg_census_hs6), partner by
-- partner and code by code, and every total has its lines: the join to the list entries neither drops a line nor
-- counts one twice (a line two entries name, such as a softwood line under both 4407 and 4407.11, stays one row).
-- A cent of rounding is allowed. Rows returned fail.
with lines as (
    select partner, year, hs6, sum(value_usd) as value_usd
    from {{ ref('int_vehicles_wood_lines') }}
    group by partner, year, hs6
)

select coalesce(l.partner, t.partner) as partner, coalesce(l.hs6, t.hs6) as hs6,
       l.value_usd as lines_usd, t.value_usd as total_usd
from lines as l
full outer join {{ ref('stg_census_hs6') }} as t on t.partner = l.partner and t.year = l.year and t.hs6 = l.hs6
where l.partner is null or t.partner is null or abs(l.value_usd - t.value_usd) > 0.01
