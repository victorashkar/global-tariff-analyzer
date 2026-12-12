-- A rule 'cap, then add' of the seed stacking_rules puts the cap on heading A: A must be a heading whose rate is a
-- total that counts the column 1 rate (rate_kind 'total', as 9903.08.24's "15%"), and B one that adds its points.
-- Checked where both headings are stored (a refresh made by hand for a test may hold neither). Rows returned fail.
select r.heading_a, r.heading_b, a.rate_kind as kind_a, b.rate_kind as kind_b
from {{ ref('stacking_rules') }} as r
join {{ ref('stg_headings') }} as a on a.htsno = r.heading_a
join {{ ref('stg_headings') }} as b on b.htsno = r.heading_b
where r.on_both = 'cap, then add'
  and (a.rate_kind <> 'total' or b.rate_kind <> 'additive')
