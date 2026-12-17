-- The PySpark job bound_rates' file (data/wto/bound_groups.csv): per place and WITS product group, the lines by how
-- they are bound, the simple and trade-weighted bound averages and the dollars they rest on. The test
-- bound_rates_match_the_spark_job holds bound_rates_by_group to it.
select
    place,
    schedule,
    cast(nullif(year, '') as integer) as year,
    product_group,
    cast(lines as integer) as lines,
    cast(ad_valorem_lines as integer) as ad_valorem_lines,
    cast(non_ad_valorem_lines as integer) as non_ad_valorem_lines,
    cast(unbound_lines as integer) as unbound_lines,
    cast(nullif(bound_simple, '') as double) as bound_simple,
    cast(exports_usd as double) as exports_usd,
    cast(matched_usd as double) as matched_usd,
    cast(weighted_usd as double) as weighted_usd,
    cast(unbound_usd as double) as unbound_usd,
    cast(non_ad_valorem_usd as double) as non_ad_valorem_usd,
    cast(nullif(bound_weighted, '') as double) as bound_weighted
from {{ source('stored', 'bound_groups') }}
