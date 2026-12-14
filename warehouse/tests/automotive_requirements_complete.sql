-- Each vehicle of stg_automotive_requirements has every threshold, and the three parts of its labor value content
-- can add up to the whole: at least the material and manufacturing points, plus at most the technology and assembly
-- points, reach the labor value content asked. Rows returned fail.
select *
from {{ ref('stg_automotive_requirements') }}
where vehicle_rvc_net_cost is null
   or core_part_rvc_net_cost is null
   or steel_originating is null
   or aluminum_originating is null
   or lvc is null
   or lvc_material_manufacturing is null
   or lvc_technology is null
   or lvc_assembly is null
   or high_wage_rate is null
   or lvc_material_manufacturing + lvc_technology + lvc_assembly != lvc
   or core_parts_listed = 0
