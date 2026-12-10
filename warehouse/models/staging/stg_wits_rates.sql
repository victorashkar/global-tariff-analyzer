-- WITS averages, one row per reporter, partner and product group. Blank cells are missing, not zero.
select
    w.reporter || '/' || w.partner || '/' || w."group" as rate_key,
    w.reporter,
    w.partner,
    w."group" as product_group,
    cast(w.year as integer) as year,
    cast(nullif(w.ahs_simple, '') as double) as ahs_simple,
    cast(nullif(w.ahs_weighted, '') as double) as ahs_weighted,
    cast(nullif(w.mfn_simple, '') as double) as mfn_simple,
    cast(nullif(w.mfn_weighted, '') as double) as mfn_weighted,
    r.refreshed_on
from {{ source('stored', 'wits') }} as w
cross join (select refreshed_on from {{ ref('stg_refreshes') }} where dataset = 'wits_rates') as r
