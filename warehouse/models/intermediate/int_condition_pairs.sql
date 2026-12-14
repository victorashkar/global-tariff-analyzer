-- Each list given by a condition no code can show, with the heading a good that does not meet it falls to: one row
-- per conditional heading (stg_lists.needs_statement), from the seed condition_pairs, which quotes the stored
-- chapter 99 text each pair rests on (the test condition_pairs_quote_the_notes holds every quote to it).
--
-- A user states the share of a conditional list's trade that meets its condition (the country page's "Share meeting
-- the condition"). The rest is not off every list: note 43(a) makes the drone headings 9903.08.21 to 9903.08.26
-- "mutually exclusive, such that an imported article will be subject to no more than one of these headings", so a
-- UK drone whose critical components are not certified is not under 9903.08.23 (+10) but under 9903.08.21 (+100) or
-- 9903.08.22 (+25), whichever subdivision of note 43(c) names its code. The five pairs:
--
--   9903.08.23  UK drones, certified               9903.08.21 9903.08.22   note 43(a)
--   9903.08.24  EU and four others' drones         9903.08.21 9903.08.22   note 43(a)
--   9903.74.09  truck parts, certified             9903.74.08              note 38(j)(ii), (h)
--   9903.91.12  intermodal chassis of China         9903.91.13              heading 9903.91.13's text
--   9903.91.14  ship-to-shore cranes                9903.91.15              note 31(l)(i)
--
-- paired_reach says where a paired heading applies within the conditional list's goods: 'its own list' for a
-- paired heading that is itself a product list (it charges only the units its list names: the drones of (c)(1) to
-- (3) or of (c)(4); 9903.74.08's subdivision (i), which note 38(j)(ii) keeps out of 9903.74.09's list, so no
-- uncertified truck part pays it), 'the same codes' for one that names the conditional list's own codes in its text
-- (9903.91.13 the three chassis codes, 9903.91.15 subheading 8426.19.00). int_condition_units applies it unit by unit.
with pairs as (
    select * from {{ ref('condition_pairs') }}
)

select
    p.heading,
    l.list_key,
    l.note,
    l.subdivision,
    p.paired_headings,
    case when exists (
        select 1 from {{ ref('stg_lists') }} as o where {{ has_word('p.paired_headings', 'o.heading') }}
    ) then 'its own list' else 'the same codes' end as paired_reach,
    p.quote_place,
    p.quote,
    p.reading
from pairs as p
join {{ ref('stg_lists') }} as l on l.heading = p.heading
where l.needs_statement
