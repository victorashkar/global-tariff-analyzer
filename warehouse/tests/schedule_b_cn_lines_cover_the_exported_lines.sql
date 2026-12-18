-- Every Schedule B line US exports to an EU member fall under, in a code the seed schedule_b_cn_lines holds, is in the
-- seed: a line Census added after the seed was written would otherwise be counted as listed without being matched.
select distinct l.hs6, l.sb8
from {{ ref('stg_census_exports_sb8') }} as l
where l.hs6 in (select hs6 from {{ ref('schedule_b_cn_lines') }})
  and l.sb8 not in (select sb8 from {{ ref('schedule_b_cn_lines') }})
