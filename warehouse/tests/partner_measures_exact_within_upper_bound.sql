-- partner_measures_on_us: the dollars the printed 8-digit lines reach are never more than the 6-digit match counts
-- (a code's listed lines are part of it), nor the points of duty; on a row measured at 6 digits ('6-digit upper
-- bound') the two are the same, and so on any row where no listed code was measured by its lines. A cent of
-- rounding is allowed. Any row is a failure.
select as_of, partner, symbol, product_group, basis, listed_usd, listed_usd_upper, extra_points, extra_points_upper
from {{ ref('partner_measures_on_us') }}
where listed_usd > listed_usd_upper + 0.01
   or coalesce(extra_points, 0) > coalesce(extra_points_upper, 0) + 0.000001
   or ((basis = '6-digit upper bound' or codes_on_lines = 0) and abs(listed_usd - listed_usd_upper) > 0.01)
