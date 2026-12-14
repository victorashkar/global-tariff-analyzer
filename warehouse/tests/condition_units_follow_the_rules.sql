-- The paired headings of the conditional lists, unit by unit (int_condition_units). Rows returned fail when:
--   a unit two paired headings name is not a 'one of the two' pair of int_list_pair_rules (note 43(a)'s mutually
--   exclusive drone headings), so charging the one the importer claims would not be the schedule's rule;
--   a paired heading is not additive or of no rate, so its points would depend on the good's column 1 rate;
--   a paired heading sets a partner's own rate (stg_partner_list_rates), which the marts do not apply to it;
--   a unit is named by more than two paired headings.
select u.heading, u.unit, 'two paired headings that are not one of the two' as failure
from {{ ref('int_condition_units') }} as u
left join {{ ref('int_list_pair_rules') }} as r
    on r.heading_a = least(u.paired_heading, u.paired_heading_lower)
   and r.heading_b = greatest(u.paired_heading, u.paired_heading_lower)
where u.headings_naming = 2 and coalesce(r.on_both, '') <> 'one of the two'
union all
select heading, unit, 'named by more than two paired headings' from {{ ref('int_condition_units') }}
where headings_naming > 2
union all
select heading, unit, 'a paired heading that is not additive or of no rate' from {{ ref('int_condition_units') }}
where paired_heading is not null and paired_rate_kind not in ('additive', 'none')
union all
select o.heading, o.partner, 'a paired heading with a partner''s own rate'
from {{ ref('stg_partner_list_rates') }} as o
join {{ ref('int_condition_pairs') }} as p on {{ has_word('p.paired_headings', 'o.heading') }}
