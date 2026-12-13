-- The date table of the Power BI model in powerbi/: every day from the first to the last date the model's facts
-- carry, with whether a refresh fell on it and whether it starts a month of USMCA claims. Power BI's time
-- functions need a table with one row per day and no gap, which the refresh dates alone are not; the fact
-- tableau_rates joins it on refresh_date and the monthly claims of tableau_usmca_claims on month (the first day
-- of each month Census reports, from April 2025), so the table starts at the first claims month and ends at the
-- last refresh. The other tables of the model are the tableau_* models, scenario_list_coverage,
-- list_pair_overlap and usmca_claimed_share_recent; scripts/warehouse.py writes this one and the star to
-- data/powerbi/ as CSV.
with bounds as (
    select
        least(r.first_day, c.first_day) as first_day,
        greatest(r.last_day, c.last_day) as last_day
    from (select min(refreshed_on) as first_day, max(refreshed_on) as last_day
          from {{ ref('tableau_refreshes') }}) as r
    cross join (select min(month) as first_day, max(month) as last_day
                from {{ ref('tableau_usmca_claims') }}) as c
),

days as (
    {{ day_series('(select first_day from bounds)', '(select last_day from bounds)', 'date_day') }}
)

select
    d.date_day as calendar_date,
    extract(year from d.date_day) as year,
    extract(month from d.date_day) as month_number,
    r.refreshed_on is not null as is_refresh_date,
    c.month is not null as is_claims_month
from days as d
left join {{ ref('tableau_refreshes') }} as r on r.refreshed_on = d.date_day
left join (select distinct month from {{ ref('tableau_usmca_claims') }}) as c on c.month = d.date_day
order by d.date_day
