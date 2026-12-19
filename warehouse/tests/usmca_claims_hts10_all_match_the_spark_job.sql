-- The Spark job usmca_claims_hts10 (data/census/usmca_claims_hts10_all.csv) and the incremental model
-- usmca_claims_monthly_hts10_all sum the same files of every chapter by month and 10-digit line: wherever the Spark
-- file holds a row, it must hold the months the model holds, and within those every line must be on both sides with the
-- same imports, claims, program-free and dutiable dollars within a cent. The kind of each rate provision comes from the
-- file's own column in Spark and from the seed rate_provisions in dbt, so the two are checked against each other here
-- too. An empty file (a refresh made by hand in the tests, before the Spark job has run) checks nothing. Rows returned
-- fail.
with spark as (
    select * from {{ ref('stg_usmca_claims_hts10_spark') }}
),

model as (
    select m.*
    from {{ ref('usmca_claims_monthly_hts10_all') }} as m
    where exists (select 1 from spark)
)

select coalesce(s.year, m.year) as year, coalesce(s.month, m.month) as month,
       coalesce(s.partner, m.partner) as partner, coalesce(s.hts10, m.hts10) as hts10,
       s.imports_usd as spark_imports_usd, m.imports_usd as dbt_imports_usd,
       s.claimed_usd as spark_claimed_usd, m.claimed_usd as dbt_claimed_usd
from spark as s
full outer join model as m on m.year = s.year and m.month = s.month and m.partner = s.partner and m.hts10 = s.hts10
where s.year is null or m.year is null
   or s.hs6 <> m.hs6
   or abs(s.imports_usd - m.imports_usd) > 0.01
   or abs(s.claimed_usd - m.claimed_usd) > 0.01
   or abs(s.claimed_dutiable_usd - m.claimed_dutiable_usd) > 0.01
   or abs(s.program_free_usd - m.program_free_usd) > 0.01
   or abs(s.dutiable_usd - m.dutiable_usd) > 0.01
