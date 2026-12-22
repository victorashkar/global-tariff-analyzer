-- The PySpark job bound_unit_aves' file (data/wto/bound_unit_aves.csv): per line bound per 100 kg and HS2022 code
-- of US exports on it, the unit value, its basis and the ad valorem equivalent. The test
-- int_bound_unit_aves_match_the_spark_job holds int_bound_unit_aves to it.
select
    place,
    schedule,
    hs6,
    line,
    matched,
    bound_text,
    cast(duty_per_100kg as double) as duty_per_100kg,
    currency,
    cast(year as integer) as year,
    cast(nullif(national_per_usd, '') as double) as national_per_usd,
    cast(value_usd as double) as value_usd,
    cast(nullif(net_wgt_kg, '') as double) as net_wgt_kg,
    net_wgt_estimated = 'true' as net_wgt_estimated,
    nullif(basis, '') as basis,
    cast(nullif(unit_value_per_100kg, '') as double) as unit_value_per_100kg,
    cast(nullif(ave, '') as double) as ave,
    nullif(reason, '') as reason
from {{ source('stored', 'bound_unit_aves_spark') }}
