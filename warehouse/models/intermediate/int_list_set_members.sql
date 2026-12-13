-- The sets of live product lists that name some unit in common, one row per set and list of it, with the list's bit.
--
-- A set is every set of two or more live headings that one unit of int_list_units is named by: all of a unit's
-- lists, and every smaller set of them. Each pair of the set must be a row of int_list_pair_rules (live headings,
-- and a list a user states a condition for only where a proclamation settles the pair), as for list_pair_overlap
-- and list_triple_overlap. list_set is the headings in number order joined by spaces; lists is how many.
--
-- bit numbers the lists of a set in number order as powers of two: the lowest heading 1, the next 2, then 4, 8, 16.
-- A part of the set (a combination of its lists) is the sum of the bits of its lists, so that the 2^n - 1 parts of
-- a set of n lists are the numbers 1 to 2^n - 1 (int_list_set_parts, list_set_overlap).
with recursive rules as (
    select * from {{ ref('int_list_pair_rules') }}
),

-- The live headings the rules pair, each once. (Grouped rather than a union: under "with recursive" DuckDB reads a
-- union of two selects as a recursive step and keeps the duplicates.)
live as (
    select heading, max(rate_kind) as rate_kind, max(points) as points, max(countries) as countries
    from (
        select heading_a as heading, rate_kind_a as rate_kind, points_a as points, countries_a as countries
        from rules
        union all
        select heading_b, rate_kind_b, points_b, countries_b
        from rules
    ) as sides
    group by heading
),

named as (
    select distinct u.heading, u.unit
    from {{ ref('int_list_units') }} as u
    join live as l on l.heading = u.heading
),

-- Every set of the lists that name one unit, built a heading at a time in number order.
unit_sets (unit, list_set, last_heading, lists) as (
    select unit, heading, heading, 1 from named
    union all
    select s.unit, s.list_set || ' ' || n.heading, n.heading, s.lists + 1
    from unit_sets as s
    join named as n on n.unit = s.unit and n.heading > s.last_heading
),

candidate_sets as (
    select distinct list_set, lists from unit_sets where lists >= 2
),

candidate_members as (
    select s.list_set, s.lists, l.heading
    from candidate_sets as s
    join live as l on {{ has_word('s.list_set', 'l.heading') }}
),

-- Only sets each of whose pairs the rules have a row for.
ruled_sets as (
    select a.list_set, a.lists
    from candidate_members as a
    join candidate_members as b on b.list_set = a.list_set and a.heading < b.heading
    join rules as r on r.heading_a = a.heading and r.heading_b = b.heading
    group by a.list_set, a.lists
    having count(*) = a.lists * (a.lists - 1) / 2
)

select
    m.list_set, m.lists, m.heading,
    cast(power(2, row_number() over (partition by m.list_set order by m.heading) - 1) as integer) as bit,
    l.rate_kind, l.points, l.countries
from candidate_members as m
join ruled_sets as s on s.list_set = m.list_set
join live as l on l.heading = m.heading
