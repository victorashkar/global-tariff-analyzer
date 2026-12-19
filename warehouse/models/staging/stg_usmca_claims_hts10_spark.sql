-- The Spark job usmca_claims_hts10's sums (data/census/usmca_claims_hts10_all.csv): Canada's and Mexico's imports and
-- USMCA claims by year, month and 10-digit line in every chapter, from the same files as stg_census_imports_hts10_all.
-- The test usmca_claims_hts10_all_match_the_spark_job holds every line to usmca_claims_monthly_hts10_all within a cent.
select
    cast(year as integer) as year,
    cast(month as integer) as month,
    partner,
    hts10,
    hs6,
    cast(imports_usd as double) as imports_usd,
    cast(claimed_usd as double) as claimed_usd,
    cast(claimed_dutiable_usd as double) as claimed_dutiable_usd,
    cast(program_free_usd as double) as program_free_usd,
    cast(dutiable_usd as double) as dutiable_usd
from {{ source('stored', 'usmca_claims_hts10_spark') }}
