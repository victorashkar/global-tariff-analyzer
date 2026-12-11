-- On list A only + on list B only + on both must equal the dollars on either list, which the mart sums on its
-- own from the units either list names. Each of the four is rounded to the cent, so up to 2 cents may differ.
-- Rows returned fail.
select heading_a, heading_b, partner, product_group, a_only_usd, b_only_usd, both_usd, union_usd
from {{ ref('list_pair_overlap') }}
where abs(a_only_usd + b_only_usd + both_usd - union_usd) > 0.02
   or a_only_share + b_only_share + both_share > 1.000000002
