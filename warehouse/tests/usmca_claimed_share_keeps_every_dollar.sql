-- The mart's whole-group rows (scope 'all') must hold every dollar of the Census imports of each partner in
-- chapters 1 to 97: a code outside every WITS group would be lost from the share without a trace. The trade off a list is never more than
-- the whole group's, and the claimed dollars, the dutiable dollars and the other free dollars of a group never add
-- up to more than its imports. Up to a cent of rounding per group is allowed. Rows returned fail.
with stored as (
    select partner, sum(value_usd) as imports_usd
    from {{ ref('stg_census_imports') }}
    where substr(hs6, 1, 2) <= '97'
    group by partner
),

whole as (
    select as_of, partner, sum(imports_usd) as imports_usd, count(*) as groups
    from {{ ref('usmca_claimed_share') }}
    where scope = 'all'
    group by as_of, partner
)

select w.partner, 'dollars lost by the groups' as problem
from whole as w
join stored as s on s.partner = w.partner
where abs(w.imports_usd - s.imports_usd) > 0.01 * w.groups
union all
select o.partner, 'more trade off list ' || o.scope || ' than in all of ' || o.product_group
from {{ ref('usmca_claimed_share') }} as o
join {{ ref('usmca_claimed_share') }} as a
  on a.as_of = o.as_of and a.partner = o.partner and a.product_group = o.product_group and a.scope = 'all'
where o.scope <> 'all' and o.imports_usd > a.imports_usd + 0.01
union all
select partner, 'claimed and dutiable dollars above imports in ' || product_group
from {{ ref('usmca_claimed_share') }}
where claimed_usd + dutiable_usd > imports_usd + 0.03
