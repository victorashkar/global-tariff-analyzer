-- On every line of usmca_claims_monthly_hts10 the dollars claimed under USMCA, free and dutiable together, lie
-- between nothing and the line's imports, and the dollars claimed free between nothing and the dollars not
-- dutiable: a claim is a part of the line's entries, so more claimed than imported is a line read twice or a
-- program or rate provision put on the wrong row. Up to a cent of rounding is allowed. Rows returned fail.
select year, month, partner, hts10, imports_usd, claimed_usd, claimed_dutiable_usd, dutiable_usd
from {{ ref('usmca_claims_monthly_hts10') }}
where claimed_usd < -0.01
   or claimed_dutiable_usd < -0.01
   or claimed_usd + claimed_dutiable_usd > imports_usd + 0.01
   or claimed_usd > imports_usd - dutiable_usd + 0.01
