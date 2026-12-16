-- Census's 6-digit codes (int_census_charges_hs6, from the 10-digit lines) add up to each country's general imports
-- in data/census/country_totals.csv (IMP_CTY.TXT of the same December file) within a dollar, at customs value, at
-- charges and at CIF, and every country of either has the other: no line was dropped or counted twice on the way
-- from the 10-digit file to the codes. Rows returned fail.
with codes as (
    select partner, year, sum(customs_usd) as customs_usd, sum(charges_usd) as charges_usd, sum(cif_usd) as cif_usd
    from {{ ref('int_census_charges_hs6') }}
    group by partner, year
),

totals as (
    select partner, cast(year as integer) as year,
           cast(general_customs_usd as bigint) as customs_usd,
           cast(general_charges_usd as bigint) as charges_usd,
           cast(general_cif_usd as bigint) as cif_usd
    from {{ source('stored', 'census_country_totals') }}
    where cast(year as integer) in (select distinct year from codes)
)

select coalesce(c.partner, t.partner) as partner, coalesce(c.year, t.year) as year,
       c.charges_usd as codes_charges_usd, t.charges_usd as total_charges_usd
from codes as c
full outer join totals as t on t.partner = c.partner and t.year = c.year
where c.partner is null or t.partner is null
   or abs(c.charges_usd - t.charges_usd) > 1
   or abs(c.customs_usd - t.customs_usd) > 1
   or abs(c.cif_usd - t.cif_usd) > 1
