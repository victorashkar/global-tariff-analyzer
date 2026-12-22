-- int_bound_unit_aves agrees with the PySpark job tariffatlas/spark/bound_unit_aves.py (data/wto/bound_unit_aves.csv)
-- on every line bound per 100 kg and code of US exports on it: the same lines, placed the same way, at the same duty,
-- on the same basis, with the unit value within a cent per 100 kg and the AVE within 0.01 points. A row on one side
-- only, or any difference, is a failure.
select coalesce(m.place, s.place) as place, coalesce(m.hs6, s.hs6) as hs6, coalesce(m.line, s.line) as line
from {{ ref('int_bound_unit_aves') }} as m
full outer join {{ ref('stg_bound_unit_aves_spark') }} as s
    on s.place = m.place and s.hs6 = m.hs6 and s.line = m.line
where m.place is null or s.place is null
   or m.matched <> s.matched
   or m.bound_text <> s.bound_text
   or abs(m.duty_per_100kg - s.duty_per_100kg) > 0.005
   or coalesce(m.basis, '-') <> coalesce(s.basis, '-')
   or coalesce(m.reason, '-') <> coalesce(s.reason, '-')
   or abs(m.value_usd - s.value_usd) > 0.01
   or abs(coalesce(m.unit_value_per_100kg, -1) - coalesce(s.unit_value_per_100kg, -1)) > 0.01
   or abs(coalesce(m.ave, -1) - coalesce(s.ave, -1)) > 0.01
   or abs(coalesce(m.national_per_usd, -1) - coalesce(s.national_per_usd, -1)) > 0.0000001
