-- The national currency per US dollar of each place whose Schedule has lines bound per 100 kg, in the export year: the
-- IMF's annual period average (data/wto/bound_exchange_rates.csv; TN/MA/20 paragraph 19).
select
    place,
    currency,
    cast(year as integer) as year,
    cast(national_per_usd as double) as national_per_usd
from {{ source('stored', 'bound_exchange_rates') }}
