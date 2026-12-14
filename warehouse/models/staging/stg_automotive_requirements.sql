-- The four tests the Appendix to USMCA Annex 4-B sets a passenger vehicle and a light truck, one row per vehicle: the
-- seed automotive_thresholds with each measure it sets alike for both ('both') given to each vehicle, and the
-- measures side by side. A vehicle meets the Appendix only if it meets every column: regional value content by net
-- cost, core parts at their own regional value content (or averaged as one super-core), originating steel and
-- aluminum among its producer's purchases, and labor value content with its three parts.
with vehicles as (
    select 'passenger vehicle' as vehicle
    union all
    select 'light truck'
),

thresholds as (
    select v.vehicle, t.measure, t.value
    from {{ ref('automotive_thresholds') }} as t
    inner join vehicles as v on t.vehicle = v.vehicle or t.vehicle = 'both'
)

select
    vehicle,
    max(case when measure = 'vehicle_rvc_net_cost' then value end) as vehicle_rvc_net_cost,
    max(case when measure = 'core_part_rvc_net_cost' then value end) as core_part_rvc_net_cost,
    max(case when measure = 'core_part_rvc_transaction_value' then value end) as core_part_rvc_transaction_value,
    max(case when measure = 'steel_originating' then value end) as steel_originating,
    max(case when measure = 'aluminum_originating' then value end) as aluminum_originating,
    max(case when measure = 'lvc' then value end) as lvc,
    max(case when measure = 'lvc_material_manufacturing' then value end) as lvc_material_manufacturing,
    max(case when measure = 'lvc_technology' then value end) as lvc_technology,
    max(case when measure = 'lvc_assembly' then value end) as lvc_assembly,
    max(case when measure = 'high_wage_rate' then value end) as high_wage_rate,
    (select count(*) from {{ ref('automotive_core_parts') }}) as core_parts_listed
from thresholds
group by vehicle
