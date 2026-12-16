-- freight_by_code has one row for every code each partner sells in stg_code_trade, and a code with Census lines
-- takes their ratio: none is left on the partner's ratio while Census has a line with a customs value. Rows
-- returned fail.
select t.partner, t.year, t.hs6, f.basis
from {{ ref('stg_code_trade') }} as t
left join {{ ref('freight_by_code') }} as f on f.partner = t.partner and f.year = t.year and f.hs6 = t.hs6
left join {{ ref('int_census_charges_hs6') }} as c
  on c.partner = t.partner and c.year = t.year and c.hs6 = t.hs6 and c.fob_to_cif is not null
where t.value_usd > 0 and (f.partner is null or (c.partner is not null and f.basis <> 'census')
                           or (c.partner is null and f.basis = 'census'))
