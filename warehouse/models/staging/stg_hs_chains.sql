-- Every 6-digit code of HS2002, HS2007, HS2012 and HS2017 followed through the WCO's correlation tables (the seed
-- hs_correlations) to the HS2022 codes it ends on: one row per code and end, with the number of editions walked
-- and one path of codes it took (the first in order when there are several). A step from one edition to the next:
-- an old code the table names goes to every new code the table prints for it; a code it does not name did not
-- change and keeps its number, if the new edition has it (a code the table forgets and the new edition drops, such
-- as HS2017's 8541.50, ends there and has no row). The relation of the whole walk, per edition:
--   ends     the HS2022 codes the old code ends on (more than one: split)
--   starts   the codes of its edition that end on the same HS2022 code (more than one: merged)
--   relation 1:1, 1:n, n:1 or n:n from those two; renumbered = 1:1 with another number.
-- tariffatlas/sql/bound_chain_walk.sql (the app) and tariffatlas/spark/bound_rates.py walk the same way; the test
-- hs_chains_end_on_live_codes holds every end to a code of HS2022.
{{ config(materialized='table') }}

with recursive codes as (
    select edition, hs6 from {{ source('stored', 'hs6_codes') }}
),

tables as (
    select distinct from_edition, to_edition from {{ ref('hs_correlations') }}
),

steps as (
    select from_edition, to_edition, from_hs6, to_hs6 from {{ ref('hs_correlations') }}
    union
    select t.from_edition, t.to_edition, c.hs6, c.hs6
    from codes as c
    join tables as t on t.from_edition = c.edition
    join codes as k on k.edition = t.to_edition and k.hs6 = c.hs6
    where not exists (
        select 1 from {{ ref('hs_correlations') }} as s
        where s.from_edition = t.from_edition and s.from_hs6 = c.hs6
    )
),

walk (start_edition, start_hs6, edition, hs6, steps_taken, path) as (
    select edition, hs6, edition, hs6, 0, cast(hs6 as varchar)
    from codes
    where edition <> 'HS2022'
    union all
    select w.start_edition, w.start_hs6, s.to_edition, s.to_hs6, w.steps_taken + 1, w.path || ' > ' || s.to_hs6
    from walk as w
    join steps as s on s.from_edition = w.edition and s.from_hs6 = w.hs6
),

ends as (
    select start_edition as edition, start_hs6 as hs6, hs6 as hs2022, max(steps_taken) as steps_taken,
           min(path) as path
    from walk
    where edition = 'HS2022'
    group by start_edition, start_hs6, hs6
),

counted as (
    select
        e.*,
        count(*) over (partition by e.edition, e.hs6) as ends,
        count(*) over (partition by e.edition, e.hs2022) as starts
    from ends as e
)

select
    edition,
    hs6,
    hs2022,
    steps_taken,
    path,
    ends,
    starts,
    case when starts > 1 then 'n' else '1' end || ':' || case when ends > 1 then 'n' else '1' end as relation,
    case when starts = 1 and ends = 1 and hs6 <> hs2022 then 1 else 0 end as renumbered
from counted
