-- What a good that does not meet a conditional list's condition pays beside another list: one row per conditional
-- heading (int_condition_pairs) and other list it is paired with in int_list_pair_rules (the certified drones of
-- note 43(d) against the car parts list, by Proclamation 11055).
--
-- Such a good is under the paired heading instead (9903.08.21 or 9903.08.22 for an uncertified drone), so it is that
-- heading's rule with the other list that holds, not the conditional one's: an uncertified EU drone on the car parts
-- list pays 9903.08.21's 100 points and the car parts' rate added ('both add', Proclamation 11055, clause (3)), not
-- the 15% cap of 9903.08.24 first. paired_on_both is the rule of int_list_pair_rules between each paired heading and
-- the other list, said from the paired side: 'both add', 'paired only', 'other only', 'one of the two', 'cap, then
-- add' or 'not settled'; where the paired headings' rules differ, or the rules have no row for one of them, 'not
-- settled'.
with rules as (
    select * from {{ ref('int_list_pair_rules') }}
),

stated as (
    select c.heading as stated_heading, r.heading_b as other_heading, c.paired_headings
    from rules as r
    join {{ ref('int_condition_pairs') }} as c on c.heading = r.heading_a
    union all
    select c.heading, r.heading_a, c.paired_headings
    from rules as r
    join {{ ref('int_condition_pairs') }} as c on c.heading = r.heading_b
),

each_paired as (
    select
        s.stated_heading, s.other_heading, h.htsno as paired_heading,
        case
            when r.on_both is null then 'not settled'
            when r.on_both = 'A only' then case when h.htsno < s.other_heading then 'paired only' else 'other only' end
            when r.on_both = 'B only' then case when h.htsno < s.other_heading then 'other only' else 'paired only' end
            else r.on_both
        end as paired_on_both
    from stated as s
    join {{ ref('stg_headings') }} as h on {{ has_word('s.paired_headings', 'h.htsno') }}
    left join rules as r
        on r.heading_a = least(h.htsno, s.other_heading) and r.heading_b = greatest(h.htsno, s.other_heading)
)

select
    stated_heading,
    other_heading,
    case when count(distinct paired_on_both) = 1 then max(paired_on_both) else 'not settled' end as paired_on_both,
    {{ sorted_distinct_agg('paired_heading', ' ') }} as paired_headings
from each_paired
group by stated_heading, other_heading
