-- Each partner's US imports per WITS product group off the passenger-vehicle and wood-product lists
-- (int_vehicles_wood_lines): the trade a country-wide heading still reaches, since heading 9903.05.90 (US note
-- 52(f)) leaves the goods on those lists to their own section 232 heading. A scenario charges the country-wide duty
-- on off_lists_share of a group only (tariffatlas/analysis.py).
--
-- Trade by group is the partner's trade by 6-digit code (UN Comtrade, stg_code_trade, its latest year), the same
-- dollars the covered shares are of. Census's 10-digit lines of 2025 say how each 6-digit code of chapters 44, 87
-- and 94 splits between the lists and the rest, for that partner:
--
--   on vehicles share of a code  = Census dollars of its lines on the vehicles list / Census dollars of the code
--   vehicles_usd (group)         = sum over the group's codes of Comtrade dollars * that share   (wood alike)
--   off_lists_usd                = imports_usd - vehicles_usd - wood_usd
--   off_lists_share              = off_lists_usd / imports_usd
--
-- A code of those chapters the partner sold in Comtrade's year but not in Census's 2025 cannot be split: it counts
-- off the lists (unsplit_usd), so the country-wide duty still reaches it. The Census columns give the same split in
-- Census's own dollars (census_usd: every line of the group's codes in the three chapters), which
-- tests/test_vehicles_wood.py works out by hand. Only groups holding one of the three chapters have rows: Wood
-- (44), Transportation (87) and Miscellaneous (94). Sums are ordered by code so that CI rebuilds the same cents.
with census_codes as (
    select
        partner, hs6,
        {{ ordered_sum('value_usd', 'hts10') }} as census_usd,
        {{ ordered_sum('case when on_vehicles then value_usd else 0.0 end', 'hts10') }} as census_vehicles_usd,
        {{ ordered_sum('case when on_wood then value_usd else 0.0 end', 'hts10') }} as census_wood_usd,
        count(case when on_vehicles or on_wood then 1 end) as lines_on_lists
    from {{ ref('int_vehicles_wood_lines') }}
    group by partner, hs6
),

groups as (
    select g.product_group, g.first_chapter, g.last_chapter
    from {{ ref('wits_groups') }} as g
    where '44' between g.first_chapter and g.last_chapter
       or '87' between g.first_chapter and g.last_chapter
       or '94' between g.first_chapter and g.last_chapter
),

codes as (
    select
        t.partner, t.year, t.hs6, g.product_group, g.first_chapter, t.value_usd,
        substr(t.hs6, 1, 2) in ('44', '87', '94') as in_chapters,
        coalesce(c.census_usd, 0.0) as census_usd,
        coalesce(c.census_vehicles_usd, 0.0) as census_vehicles_usd,
        coalesce(c.census_wood_usd, 0.0) as census_wood_usd,
        coalesce(c.lines_on_lists, 0) as lines_on_lists
    from {{ ref('stg_code_trade') }} as t
    join groups as g on substr(t.hs6, 1, 2) between g.first_chapter and g.last_chapter
    left join census_codes as c on c.partner = t.partner and c.hs6 = t.hs6
    where t.value_usd > 0
),

grouped as (
    select
        partner, year, product_group, first_chapter,
        {{ ordered_sum('value_usd', 'hs6') }} as imports_usd,
        {{ ordered_sum('case when in_chapters and census_usd > 0 then value_usd else 0.0 end', 'hs6') }} as split_usd,
        {{ ordered_sum('case when in_chapters and census_usd <= 0 then value_usd else 0.0 end', 'hs6') }} as unsplit_usd,
        {{ ordered_sum('case when census_usd > 0 then value_usd * census_vehicles_usd / census_usd else 0.0 end', 'hs6') }} as vehicles_usd,
        {{ ordered_sum('case when census_usd > 0 then value_usd * census_wood_usd / census_usd else 0.0 end', 'hs6') }} as wood_usd,
        {{ ordered_sum('census_usd', 'hs6') }} as census_usd,
        {{ ordered_sum('census_vehicles_usd', 'hs6') }} as census_vehicles_usd,
        {{ ordered_sum('census_wood_usd', 'hs6') }} as census_wood_usd,
        count(case when lines_on_lists > 0 then 1 end) as codes_on_lists
    from codes
    group by partner, year, product_group, first_chapter
),

as_of as (
    select cast(greatest(cast({{ json_field('lists', 'retrieved') }} as date),
                         cast({{ json_field('comtrade', 'retrieved') }} as date),
                         cast({{ json_field('census_hts10', 'retrieved') }} as date)) as date) as as_of
    from {{ source('stored', 'manifest') }}
)

select
    a.as_of,
    partner,
    year,
    census_year,
    product_group,
    round(imports_usd, 2) as imports_usd,
    round(split_usd, 2) as split_usd,
    round(unsplit_usd, 2) as unsplit_usd,
    round(vehicles_usd, 2) as vehicles_usd,
    round(wood_usd, 2) as wood_usd,
    round(imports_usd - vehicles_usd - wood_usd, 2) as off_lists_usd,
    round(case when imports_usd > 0 then (imports_usd - vehicles_usd - wood_usd) / imports_usd end, 9) as off_lists_share,
    round(census_usd, 2) as census_usd,
    round(census_vehicles_usd, 2) as census_vehicles_usd,
    round(census_wood_usd, 2) as census_wood_usd,
    round(census_usd - census_vehicles_usd - census_wood_usd, 2) as census_off_lists_usd,
    codes_on_lists
from grouped
cross join as_of as a
cross join (select max(year) as census_year from {{ ref('stg_census_hts10') }}) as y
where imports_usd > 0
order by partner, first_chapter
