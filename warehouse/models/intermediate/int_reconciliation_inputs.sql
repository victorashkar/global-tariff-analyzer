-- One row per partner with Comtrade codes and an IMF figure in the reconciliation year: every figure
-- comtrade_imf_reconciliation steps through, in whole dollars. Comtrade's values are CIF (its primaryValue);
-- its totals over all goods give the same flow at FOB too. Census's figures are its December file as it stands today.
{% set year = var('reconciliation_year') %}
with codes as (
    select partner, sum(cast(value_usd as bigint)) as codes_usd, count(*) as codes
    from {{ source('stored', 'code_trade') }}
    where cast(year as integer) = {{ year }}
    group by partner
),

imf as (
    select partner, cast(imports_usd as bigint) as imf_usd
    from {{ source('stored', 'imf_imports') }}
    where cast(year as integer) = {{ year }} and partner <> 'WLD' and imports_usd <> ''
),

chapter99 as (
    select partner, cast(chapter99_usd as bigint) as chapter99_usd
    from {{ source('stored', 'comtrade_chapter99') }}
    where cast(year as integer) = {{ year }} and chapter99_usd <> ''
),

totals as (
    select partner, cast(cif_usd as bigint) as cif_usd, cast(fob_usd as bigint) as fob_usd
    from {{ source('stored', 'comtrade_totals') }}
    where cast(year as integer) = {{ year }}
),

census as (
    select
        partner,
        cast(general_customs_usd as bigint) as census_customs_usd,
        cast(general_charges_usd as bigint) as census_charges_usd,
        cast(consumption_customs_usd as bigint) as census_consumption_usd,
        cast(chapter98_cif_usd as bigint) as census_chapter98_usd,
        cast(chapter99_cif_usd as bigint) as census_chapter99_usd
    from {{ source('stored', 'census_country_totals') }}
    where cast(year as integer) = {{ year }}
),

-- The Census customs value of the places Comtrade counts inside the partner's area (seed partner_areas).
attributed as (
    select a.partner, sum(c.census_customs_usd) as attributed_usd,
           {{ sorted_distinct_agg('a.includes_name', ', ') }} as attributed_places
    from {{ ref('partner_areas') }} as a
    join census as c on c.partner = a.includes
    group by a.partner
)

select
    i.partner,
    {{ year }} as year,
    i.imf_usd,
    coalesce(a.attributed_usd, 0) as attributed_usd,
    a.attributed_places,
    t.fob_usd is not null as has_comtrade_total,
    coalesce(t.fob_usd, i.imf_usd + coalesce(a.attributed_usd, 0)) as fob_usd,
    coalesce(t.cif_usd, t.fob_usd, i.imf_usd + coalesce(a.attributed_usd, 0)) as cif_usd,
    coalesce(h.chapter99_usd, 0) as chapter99_usd,
    h.chapter99_usd is not null as has_chapter99,
    c.codes_usd,
    c.codes,
    coalesce(s.census_chapter98_usd, 0) as census_chapter98_usd,
    coalesce(s.census_chapter99_usd, 0) as census_chapter99_usd,
    s.census_customs_usd,
    s.census_charges_usd,
    s.census_consumption_usd
from imf as i
join codes as c on c.partner = i.partner
left join totals as t on t.partner = i.partner
left join chapter99 as h on h.partner = i.partner
left join census as s on s.partner = i.partner
left join attributed as a on a.partner = i.partner
