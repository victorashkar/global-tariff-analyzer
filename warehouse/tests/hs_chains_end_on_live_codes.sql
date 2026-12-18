-- Every walk of stg_hs_chains ends on a live HS2022 code (one of data/hs/hs6_codes.csv's HS2022 codes), and every
-- code a Schedule prints that the walk follows ends on one. The test fails on a row that ends elsewhere, or on a code
-- of an edition before HS2022 that has no end other than the ones listed here: codes the WCO's tables leave without
-- a successor (deleted as empty, such as HS2017's 3002.19, or forgotten, such as HS2017's 8541.50, whose goods went
-- to 8541.51 and 8541.59 by a row of words, not of codes).
with live as (
    select hs6 from {{ source('stored', 'hs6_codes') }} where edition = 'HS2022'
),

dead_ends as (
    select c.edition, c.hs6
    from {{ source('stored', 'hs6_codes') }} as c
    where c.edition <> 'HS2022'
      and not exists (select 1 from {{ ref('stg_hs_chains') }} as h where h.edition = c.edition and h.hs6 = c.hs6)
)

select h.edition, h.hs6, h.hs2022, 'ends on a code HS2022 does not have' as problem
from {{ ref('stg_hs_chains') }} as h
where h.hs2022 not in (select hs6 from live)
union all
select edition, hs6, null, 'no end'
from dead_ends
where hs6 not in ('300219', '854150', '482312', '482319', '291636')
