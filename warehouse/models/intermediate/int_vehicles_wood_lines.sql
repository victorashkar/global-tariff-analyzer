-- Each 10-digit line of stg_census_hts10, marked on the passenger-vehicle list, on the wood-product list or on
-- neither. The lists are the code lists of the section 232 headings whose goods the country-wide headings leave
-- out (heading 9903.05.90, US note 52(f): "passenger vehicles ... and light trucks; ... wood products"):
--
--   vehicles  9903.94.01  US note 33(b), passenger vehicles and light trucks (8 digits, chapter 87)
--   wood      9903.76.01  note 37(b), softwood timber and lumber (chapter 44)
--             9903.76.02  note 37(d), upholstered wooden furniture (10 digits, chapter 94)
--             9903.76.03  note 37(f), kitchen cabinets and vanities and their parts (10 digits, chapter 94)
--
-- A line is on a list when one of the list's entries is a prefix of its number, while the heading is in force
-- (stg_headings). A 6-digit code cannot say this: 8703.23 holds the passenger cars of 8703.23.01 and nothing
-- else, but 8704.21 holds light trucks and heavier ones, 9401.61 upholstered wooden seats among others. The car
-- parts of note 33(g) are not here: they are charged as a list of their own, and their codes lie in chapters the
-- Census file does not hold.
with lists as (
    select
        c.heading,
        c.hts_prefix,
        case when c.heading = '9903.94.01' then 'vehicles' else 'wood' end as list_name
    from {{ ref('stg_list_codes') }} as c
    join {{ ref('stg_headings') }} as h on h.htsno = c.heading
    where c.heading in ('9903.94.01', '9903.76.01', '9903.76.02', '9903.76.03') and h.status = 'in force'
),

-- One row per line and list at most, however many entries of the list are prefixes of it.
matched as (
    select
        t.partner, t.year, t.hts10,
        min(case when l.list_name = 'vehicles' then l.heading end) as vehicles_heading,
        min(case when l.list_name = 'wood' then l.heading end) as wood_heading
    from {{ ref('stg_census_hts10') }} as t
    join lists as l on substr(t.hts10, 1, length(l.hts_prefix)) = l.hts_prefix
    group by t.partner, t.year, t.hts10
)

select
    t.partner, t.year, t.hts10, t.hs6, t.chapter, t.value_usd,
    m.vehicles_heading,
    m.wood_heading,
    m.vehicles_heading is not null as on_vehicles,
    m.wood_heading is not null as on_wood
from {{ ref('stg_census_hts10') }} as t
left join matched as m on m.partner = t.partner and m.year = t.year and m.hts10 = t.hts10
