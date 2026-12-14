-- The two parts of a conditional list's trade add up to the listed trade, to the cent, in each mart that carries
-- them. Rows returned fail.
--   scenario_list_coverage: paired_usd (a paired heading names it) + unpaired_usd (none does), each summed on its own,
--   equals covered_usd within a cent;
--   list_pair_overlap: the paired dollars of the stated side's only part and of the part on both are within those
--   parts;
--   list_set_overlap: a part's paired dollars are within the part, a set has at most one conditional list, and a
--   part with one has at most two lists (paired_on_part is never 'not settled' for want of a rule).
select heading, partner, product_group, 'coverage: paired + unpaired is not covered' as failure
from {{ ref('scenario_list_coverage') }}
where paired_headings <> '' and abs(paired_usd + unpaired_usd - covered_usd) > 0.01
union all
select heading, partner, product_group, 'coverage: paired dollars beyond the covered dollars'
from {{ ref('scenario_list_coverage') }}
where paired_usd > covered_usd + 0.01 or paired_usd < 0
union all
select heading, partner, product_group, 'coverage: paired dollars on a list given by no condition'
from {{ ref('scenario_list_coverage') }}
where paired_headings = '' and paired_usd <> 0
union all
select heading_a || ' ' || heading_b, partner, product_group, 'pair: paired dollars beyond their part'
from {{ ref('list_pair_overlap') }}
where both_paired_usd > both_usd + 0.01
   or stated_only_paired_usd > case when stated_heading = heading_a then a_only_usd else b_only_usd end + 0.01
   or (stated_heading = '' and (stated_only_paired_usd <> 0 or both_paired_usd <> 0))
union all
select list_set, partner, product_group, 'set: paired dollars beyond their part'
from {{ ref('list_set_overlap') }}
where paired_usd > part_usd + 0.01
union all
select list_set, partner, product_group, 'set: a part with the conditional list and more than one other'
from {{ ref('list_set_overlap') }}
where stated_heading <> '' and part_lists > 2
union all
select s.list_set, '', '', 'set: more than one conditional list'
from {{ ref('int_list_set_members') }} as s
join {{ ref('int_condition_pairs') }} as c on c.heading = s.heading
group by s.list_set
having count(*) > 1
