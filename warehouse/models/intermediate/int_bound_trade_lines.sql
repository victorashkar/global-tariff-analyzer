-- What each place whose WTO Schedule was read buys from the US, code by code (HS2022, stg_us_exports_bound), put on
-- the bound lines it falls under (stg_wto_bound_lines), with the Schedule's HS edition converted to the trade's
-- (stg_hs_chains from data/wto/bound_editions.csv). One row per line a code's dollars rest on:
--   matched = 'direct'       the Schedule prints the code: one row per line, the code's dollars shared evenly
--   matched = 'correlation'  it does not, but codes it prints end on it (sources). From one source (renumbered, or
--                            split into several new codes) the new code takes that code's lines as they are, its
--                            dollars shared evenly among them. From several (merged) it is one row at the highest
--                            bound of their lines (bound_low the lowest: the range), unbound if any of them is
--                            unbound and per unit if any is, differ = 1 when the bounds differ ('merged, bounds
--                            differ')
--   matched = 'none'         neither: one row with no line
-- tariffatlas/sql/bound_chain_walk.sql (the app) and tariffatlas/spark/bound_rates.py give the same rows; the mart
-- bound_rates_by_group adds them up.
{{ config(materialized='table') }}

with lines as (
    select place, schedule, line, hs6, kind, bound_rate from {{ ref('stg_wto_bound_lines') }}
),

printed as (
    select place, schedule, hs6, count(*) as lines from lines group by place, schedule, hs6
),

bought as (
    select
        e.place, e.hs6, e.product_group, e.value_usd, p.schedule, b.hs_edition,
        exists (select 1 from printed as d where d.place = e.place and d.hs6 = e.hs6) as is_printed
    from {{ ref('stg_us_exports_bound') }} as e
    join {{ source('stored', 'bound_places') }} as p on p.place = e.place
    join {{ source('stored', 'bound_editions') }} as b on b.schedule = p.schedule
),

sources as (
    select b.place, b.schedule, b.hs6, b.product_group, c.hs6 as old_hs6, b.value_usd, pr.lines
    from bought as b
    join {{ ref('stg_hs_chains') }} as c on c.edition = b.hs_edition and c.hs2022 = b.hs6
    join printed as pr on pr.place = b.place and pr.hs6 = c.hs6
    where not b.is_printed
),

source_counts as (
    select place, hs6, count(*) as sources, {{ sorted_distinct_agg('old_hs6', ' ') }} as old_codes
    from sources
    group by place, hs6
)

select b.place, b.hs6, b.product_group, 'direct' as matched, b.hs6 as old_codes, 1 as sources, l.line, l.kind,
       l.bound_rate, l.bound_rate as bound_low, 0 as differ, b.value_usd, b.value_usd / n.lines as line_usd
from bought as b
join printed as n on n.place = b.place and n.hs6 = b.hs6
join lines as l on l.place = b.place and l.hs6 = b.hs6
where b.is_printed

union all

select s.place, s.hs6, s.product_group, 'correlation', c.old_codes, 1, l.line, l.kind, l.bound_rate, l.bound_rate, 0,
       s.value_usd, s.value_usd / s.lines
from sources as s
join source_counts as c on c.place = s.place and c.hs6 = s.hs6 and c.sources = 1
join lines as l on l.place = s.place and l.hs6 = s.old_hs6

union all

select s.place, s.hs6, s.product_group, 'correlation', c.old_codes, c.sources, cast(null as varchar),
       case when max(case when l.kind = 'unbound' then 1 else 0 end) = 1 then 'unbound'
            when max(case when l.kind = 'non ad valorem' then 1 else 0 end) = 1 then 'non ad valorem'
            else 'ad valorem' end,
       case when max(case when l.kind <> 'ad valorem' then 1 else 0 end) = 0 then max(l.bound_rate) end,
       case when max(case when l.kind <> 'ad valorem' then 1 else 0 end) = 0 then min(l.bound_rate) end,
       case when max(case when l.kind <> 'ad valorem' then 1 else 0 end) = 0
             and max(l.bound_rate) > min(l.bound_rate) then 1 else 0 end,
       s.value_usd, s.value_usd
from sources as s
join source_counts as c on c.place = s.place and c.hs6 = s.hs6 and c.sources > 1
join lines as l on l.place = s.place and l.hs6 = s.old_hs6
group by s.place, s.hs6, s.product_group, c.old_codes, c.sources, s.value_usd

union all

select b.place, b.hs6, b.product_group, 'none', cast(null as varchar), 0, cast(null as varchar),
       cast(null as varchar), cast(null as double), cast(null as double), 0, b.value_usd, b.value_usd
from bought as b
where not b.is_printed
  and not exists (select 1 from source_counts as s where s.place = b.place and s.hs6 = b.hs6)
