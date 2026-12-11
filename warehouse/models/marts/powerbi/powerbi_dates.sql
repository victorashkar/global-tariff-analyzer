-- The date table of the Power BI model in powerbi/: every day from the first to the last refresh date of
-- tableau_refreshes, with whether a refresh fell on it. Power BI's time functions need a table with one row per
-- day and no gap, which the refresh dates alone are not; the fact tableau_rates joins it on refresh_date.
-- The other tables of the model are the four tableau_* models, scenario_list_coverage and list_pair_overlap;
-- scripts/warehouse.py writes this one and the four to data/powerbi/ as CSV.
with bounds as (
    select min(refreshed_on) as first_day, max(refreshed_on) as last_day
    from {{ ref('tableau_refreshes') }}
),

days as (
    {{ day_series('(select first_day from bounds)', '(select last_day from bounds)', 'date_day') }}
)

select
    d.date_day as calendar_date,
    extract(year from d.date_day) as year,
    extract(month from d.date_day) as month_number,
    r.refreshed_on is not null as is_refresh_date
from days as d
left join {{ ref('tableau_refreshes') }} as r on r.refreshed_on = d.date_day
order by d.date_day
