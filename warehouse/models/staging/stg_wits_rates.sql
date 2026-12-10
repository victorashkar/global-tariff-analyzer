-- WITS averages, one row per reporter, partner and product group, with the bound rates of the same reporter
-- beside them. Blank cells are missing, not zero.
--
-- A binding is a commitment to every WTO member, so the bound columns sit on the rows whose partner is the
-- world (WLD). Bound rates come for three groups: 'All Products' matches the WITS table's row; 'Manufactured
-- products' and 'Primary products' are not WITS table groups, so they get rows of their own with only the
-- bound columns, and their year is the bound year. The snapshot of this model dates every change to either.
with rates as (
    select
        w.reporter,
        w.partner,
        w."group" as product_group,
        cast(w.year as integer) as year,
        cast(nullif(w.ahs_simple, '') as double) as ahs_simple,
        cast(nullif(w.ahs_weighted, '') as double) as ahs_weighted,
        cast(nullif(w.mfn_simple, '') as double) as mfn_simple,
        cast(nullif(w.mfn_weighted, '') as double) as mfn_weighted,
        cast(nullif(w.mfn_duty_free_share, '') as double) as mfn_duty_free_share,
        cast(nullif(w.ahs_duty_free_share, '') as double) as ahs_duty_free_share
    from {{ source('stored', 'wits') }} as w
),

bound as (
    select reporter, 'WLD' as partner, product_group, year as bound_year, bound_simple, bound_lines_share,
           mfn_simple as bound_mfn_simple
    from {{ ref('stg_wits_bound') }}
),

joined as (
    select
        coalesce(r.reporter, b.reporter) as reporter,
        coalesce(r.partner, b.partner) as partner,
        coalesce(r.product_group, b.product_group) as product_group,
        coalesce(r.year, b.bound_year) as year,
        r.ahs_simple, r.ahs_weighted, r.mfn_simple, r.mfn_weighted, r.mfn_duty_free_share, r.ahs_duty_free_share,
        b.bound_year, b.bound_simple, b.bound_lines_share, b.bound_mfn_simple
    from rates as r
    full outer join bound as b using (reporter, partner, product_group)
)

select
    j.reporter || '/' || j.partner || '/' || j.product_group as rate_key,
    j.*,
    r.refreshed_on
from joined as j
cross join (select refreshed_on from {{ ref('stg_refreshes') }} where dataset = 'wits_rates') as r
