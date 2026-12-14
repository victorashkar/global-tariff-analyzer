-- A tariff-rate quota's dollars stay within its list: the share within the quota is between 0 and 1 and every Census
-- line it counts is in vehicles (unit NO); the dollars of the quota's subheadings are within the list's covered
-- dollars, the dollars within the quota within those, and only the quota's partner and list carry any. Rows
-- returned fail.
select quota_heading as heading, partner, '' as product_group, 'fill outside 0 to 1, or a line not in vehicles' as failure
from {{ ref('int_list_quotas') }}
where quota_fill <= 0 or quota_fill > 1 or lines_not_counted > 0 or vehicles <= 0
union all
select heading, partner, product_group, 'quota dollars beyond the list'
from {{ ref('scenario_list_coverage') }}
where quota_usd > covered_usd + 0.01 or within_quota_usd > quota_usd + 0.01
union all
select c.heading, c.partner, c.product_group, 'quota on a list or partner the quota does not name'
from {{ ref('scenario_list_coverage') }} as c
left join {{ ref('int_list_quotas') }} as q on q.list_heading = c.heading and q.partner = c.partner
where c.quota_heading <> '' and q.quota_heading is null
