-- Eighth fact of the Tableau extract, and a table of the Power BI model: a tariff-rate quota filled month by month in
-- order of entry (quota_fill_monthly: note 33(i)'s 9903.94.31 on the UK's cars, at most 25,000 a quarter plus what is
-- carried into it, and 100,000 a year), one row per quota and month, with the month's cars and dollars, the quarter's
-- room and its cars within, and the month's cars and dollars within the quota (at quota_points) and beyond it (at the
-- list's list_points). It joins tableau_countries (partner_iso3). The Power BI measures 'Quota share within (%)' and
-- 'Quota duty (USD)' divide and add the sums over the months in view, so a quarter's or the year's share is its
-- dollars within over its dollars, not an average of the months'.
select
    quota_heading,
    list_heading,
    partner as partner_iso3,
    year,
    quarter,
    month_start as month,
    vehicles,
    census_usd,
    carried_in,
    room,
    quarter_vehicles,
    quarter_within,
    within_vehicles,
    beyond_vehicles,
    within_usd,
    beyond_usd,
    quota_points,
    list_points
from {{ ref('quota_fill_monthly') }}
