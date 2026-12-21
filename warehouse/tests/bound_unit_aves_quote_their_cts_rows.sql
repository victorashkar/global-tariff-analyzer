-- Every line int_bound_unit_aves converts is a line of the stored Consolidated Tariff Schedules
-- (data/wto/bound_lines.csv, stg_wto_bound_lines) of the same place, printed per 100 kg exactly as the duty it
-- converts ("209.00 Fr./100 kg brut" for 209 francs), kept there as non ad valorem with no rate, and its AVE gives
-- back that duty: AVE / 100 x unit value x francs per dollar = francs per 100 kg, within half a centime. A line the
-- Schedule does not hold, or holds otherwise, is a failure.
select a.place, a.hs6, a.line
from {{ ref('int_bound_unit_aves') }} as a
left join {{ ref('stg_wto_bound_lines') }} as l on l.place = a.place and l.line = a.line
where l.line is null
   or l.kind <> 'non ad valorem'
   or l.bound_rate is not null
   or l.bound_text <> a.bound_text
   or l.bound_text <> cast(round(a.duty_per_100kg, 2) as decimal(18, 2)) || ' Fr./100 kg brut'
   or (a.ave is not null
       and abs(a.ave / 100 * a.unit_value_per_100kg * a.national_per_usd - a.duty_per_100kg) > 0.005)
   or (a.ave is null and a.reason is null)
