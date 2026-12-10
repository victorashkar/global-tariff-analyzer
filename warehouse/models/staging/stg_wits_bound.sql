-- Bound rates as WITS computes them, one row per reporter and group (all products, manufactured products,
-- primary products): the latest year with a bound simple average, and the binding coverage and MFN simple
-- average of that same year. Blank cells are missing, not zero. A bound average covers the bound lines only.
select
    b.reporter || '/' || b.product_group as bound_key,
    b.reporter,
    b.product_group,
    cast(b.year as integer) as year,
    cast(nullif(b.bound_simple, '') as double) as bound_simple,
    cast(nullif(b.bound_lines_share, '') as double) as bound_lines_share,
    cast(nullif(b.mfn_simple, '') as double) as mfn_simple,
    r.refreshed_on
from {{ source('stored', 'wits_bound') }} as b
cross join (select refreshed_on from {{ ref('stg_refreshes') }} where dataset = 'wits_rates') as r
