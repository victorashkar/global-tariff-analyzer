-- Each list of each part of list_set_overlap, for each partner, with the rate the partner is charged on it: the rows
-- the app and the Power BI measure 'Duty on chosen lists (points)' work a part's points out from for a given
-- column 1 rate. One row per date, set, partner, part and list of the part.
--
--   rate_kind 'additive'   the list adds its points to the column 1 rate
--   rate_kind 'total'      the list's points are the duty in all, column 1 included (Japan's car parts at 15%; the
--                          EU drones' cap of 15), so it adds max(0, points - column 1)
--
-- A part's points: the lists charged added (charged), less the smaller of the two in a mutually exclusive pair
-- (in_one_of); the largest list of the part where on_part is 'not settled'.
with overlap as (
    select distinct as_of, list_set, partner, mask, on_part from {{ ref('list_set_overlap') }}
)

select
    o.as_of, o.list_set, o.partner, o.mask, p.heading, p.charged, p.in_one_of, o.on_part,
    r.rate_heading, r.rate_kind, r.points
from overlap as o
join {{ ref('int_list_set_parts') }} as p on p.list_set = o.list_set and p.mask = o.mask
join {{ ref('int_list_set_reach') }} as r on r.list_set = o.list_set and r.partner = o.partner
                                          and r.heading = p.heading
order by o.as_of, o.list_set, o.partner, o.mask, p.heading
