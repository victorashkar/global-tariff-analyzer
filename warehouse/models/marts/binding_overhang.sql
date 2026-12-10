-- How far each reporter could raise its MFN tariffs before breaking its WTO bindings, per group: the bound
-- simple average minus the MFN simple average of the same year, both computed by WITS.
--
-- The overhang is given only where it means something:
--   fully bound      at least 99 lines in 100 are bound and the bound average is not below the applied one:
--                    overhang = bound_simple - mfn_simple.
--   partly bound     more than 1 line in 100 is unbound. Those lines have no ceiling at all, and the bound
--                    average covers the bound lines only while the applied average covers every line, so the
--                    difference of the two is not the room on any set of lines: no overhang.
--   not comparable   fully bound, but the bound average is below the applied one. Applied rates above their
--                    bindings would break the commitment, so the two averages are not measured alike (most
--                    likely duties stated or bound per unit), and the gap is not a negative room.
--   unbound          no line is bound.
--   no applied rate  no MFN average for the bound year.
{% set fully_bound = 99.0 %}
with judged as (
    select
        b.reporter, b.product_group, b.year, b.bound_simple, b.mfn_simple, b.bound_lines_share,
        b.bound_simple - b.mfn_simple as gap_of_averages,
        case
            when b.bound_lines_share is null or b.bound_lines_share = 0 then 'unbound'
            when b.bound_lines_share < {{ fully_bound }} then 'partly bound'
            when b.mfn_simple is null then 'no applied rate'
            when b.bound_simple < b.mfn_simple then 'not comparable'
            else 'fully bound'
        end as binding
    from {{ ref('stg_wits_bound') }} as b
)

select
    reporter,
    product_group,
    year,
    bound_simple,
    mfn_simple,
    bound_lines_share,
    round(100 - bound_lines_share, 2) as unbound_lines_share,
    binding,
    case when binding = 'fully bound' then round(gap_of_averages, 2) end as overhang,
    round(gap_of_averages, 2) as gap_of_averages
from judged
order by reporter, product_group
