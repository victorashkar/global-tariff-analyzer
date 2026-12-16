-- Census's CIF value is the customs value plus the import charges, line by line: the charges are the difference the
-- issue calls freight (CIF minus customs value). Rows returned fail.
select partner, year, hts10, customs_usd, charges_usd, cif_usd
from {{ ref('stg_census_charges') }}
where customs_usd + charges_usd <> cif_usd
