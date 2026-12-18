-- The 10-digit lines of the quota's own year (stg_census_quota_year) add up, month by month and 6-digit code, to the
-- partner's totals by 6-digit code that the same Census files give when summed on their own
-- (stg_census_quota_year_hs6), to the dollar. Each of note 33(i)'s twelve subheadings is the only 8-digit subheading of
-- its 6-digit code, so nothing else may sit between the two: a line read twice, a line the subheading match dropped, or
-- a month of lines with no totals beside it shows here. Rows returned fail.
with lines as (
    select quota_heading, partner, year, month, substr(hts10, 1, 6) as hs6, sum(value_usd) as line_usd
    from {{ ref('stg_census_quota_year') }}
    group by quota_heading, partner, year, month, substr(hts10, 1, 6)
)

select
    coalesce(l.quota_heading, t.quota_heading) as quota_heading,
    coalesce(l.month, t.month) as month,
    coalesce(l.hs6, t.hs6) as hs6,
    l.line_usd,
    t.value_usd as hs6_usd
from lines as l
full outer join {{ ref('stg_census_quota_year_hs6') }} as t
    on t.quota_heading = l.quota_heading and t.partner = l.partner and t.year = l.year and t.month = l.month
   and t.hs6 = l.hs6
where t.hs6 is null or coalesce(l.line_usd, 0) <> t.value_usd
