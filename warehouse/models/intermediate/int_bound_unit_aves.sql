-- Ad valorem equivalents (AVEs) of the bound duties set per 100 kg (Switzerland's "8.00 Fr./100 kg brut"), line by
-- line, from the unit value of what the US sells under each code. One row per line bound per 100 kg and HS2022 code
-- of US exports that falls on it, placed as int_bound_trade_lines places it: the Schedule prints the code ('direct')
-- or one code it prints ends on it through the WCO's correlation ('correlation'). A code several printed codes merged
-- into has no single line and no row here (the mart counts its dollars as per unit, unconverted).
--
--   unit_value_per_100kg  dollars per 100 kg, by basis, in the order of the WTO's guidelines (TN/MA/20, 2007):
--                         'reported'   100 x value / net kg of the code, its weight reported by Comtrade (not
--                                      estimated) on at least $7,500 of trade (paragraph 12)
--                         'heading'    otherwise 100 x value / net kg over the codes of its 4-digit heading that
--                                      are 'reported' (paragraph 13(b): a higher level related line)
--                         'estimated'  otherwise 100 x value / net kg of the code with Comtrade's estimated weight
--                                      (not a WTO step: the last one taken here, kept apart)
--   ave                   100 x duty_per_100kg / (unit_value_per_100kg x national_per_usd) (paragraph 6), the rate
--                         the IMF's annual period average (paragraph 19); null with reason 'no weight' or
--                         'no exchange rate'
--
-- tariffatlas/bound_unit_aves.py (plain Python) and the PySpark job bound_unit_aves take the same steps; the test
-- int_bound_unit_aves_match_the_spark_job holds this model to the Spark file within a cent.
{{ config(materialized='table') }}

with lines as (
    select place, schedule, line, hs6, bound_text, {{ bound_duty_per_100kg('schedule', 'bound_text') }} as duty
    from {{ ref('stg_wto_bound_lines') }}
),

unit_places as (
    select distinct place, schedule from lines where duty is not null
),

printed as (
    select distinct l.place, l.hs6 from lines as l join unit_places as u on u.place = l.place
),

weights as (
    select w.*, u.schedule, b.hs_edition,
           exists (select 1 from printed as p where p.place = w.place and p.hs6 = w.hs6) as is_printed
    from {{ ref('stg_us_exports_bound_weights') }} as w
    join unit_places as u on u.place = w.place
    join {{ source('stored', 'bound_editions') }} as b on b.schedule = u.schedule
),

sources as (
    select w.place, w.hs6, c.hs6 as old_hs6
    from weights as w
    join {{ ref('stg_hs_chains') }} as c on c.edition = w.hs_edition and c.hs2022 = w.hs6
    join printed as p on p.place = w.place and p.hs6 = c.hs6
    where not w.is_printed
),

single as (
    select place, hs6, min(old_hs6) as old_hs6 from sources group by place, hs6 having count(*) = 1
),

placed as (
    select w.place, w.hs6, 'direct' as matched, w.hs6 as old_hs6 from weights as w where w.is_printed
    union all
    select place, hs6, 'correlation', old_hs6 from single
),

reported as (
    select place, hs6, value_usd, net_wgt_kg,
           coalesce(net_wgt_kg, 0) > 0 and not net_wgt_estimated and value_usd >= 7500 as is_reported
    from {{ ref('stg_us_exports_bound_weights') }}
),

headings as (
    select place, substr(hs6, 1, 4) as hs4, sum(value_usd) as heading_usd, sum(net_wgt_kg) as heading_kg
    from reported
    where is_reported
    group by place, substr(hs6, 1, 4)
),

valued as (
    select
        w.place, w.year, w.hs6, w.value_usd, w.net_wgt_kg, w.net_wgt_estimated,
        case when r.is_reported then 'reported'
             when h.heading_kg is not null then 'heading'
             when coalesce(w.net_wgt_kg, 0) > 0 then 'estimated' end as basis,
        case when r.is_reported then 100 * w.value_usd / w.net_wgt_kg
             when h.heading_kg is not null then 100 * h.heading_usd / h.heading_kg
             when coalesce(w.net_wgt_kg, 0) > 0 then 100 * w.value_usd / w.net_wgt_kg end as unit_value_per_100kg
    from weights as w
    join reported as r on r.place = w.place and r.hs6 = w.hs6
    left join headings as h on h.place = w.place and h.hs4 = substr(w.hs6, 1, 4)
)

select
    p.place,
    l.schedule,
    p.hs6,
    l.line,
    p.matched,
    l.bound_text,
    l.duty as duty_per_100kg,
    coalesce(x.currency, case when l.schedule = 'CHE' then 'CHF' end) as currency,
    v.year,
    x.national_per_usd,
    v.value_usd,
    v.net_wgt_kg,
    v.net_wgt_estimated,
    v.basis,
    v.unit_value_per_100kg,
    100 * l.duty / (v.unit_value_per_100kg * x.national_per_usd) as ave,
    case when v.basis is null then 'no weight'
         when x.national_per_usd is null then 'no exchange rate' end as reason
from placed as p
join lines as l on l.place = p.place and l.hs6 = p.old_hs6 and l.duty is not null
join valued as v on v.place = p.place and v.hs6 = p.hs6
left join {{ ref('stg_bound_exchange_rates') }} as x on x.place = p.place and x.year = v.year
