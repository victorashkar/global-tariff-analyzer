-- The WTO notices of proposed suspension of concessions against US goods (data/wto/notices.csv): one row per notice,
-- its status with the sentence that says it, quoted word for word from the notice (tests/test_wto_notices.py finds
-- every quote in the notice's stored text), and the rate its form sentence names, null when it names none.
select
    symbol,
    member,
    cast(circulated as date) as circulated,
    status,
    status_quote,
    cast(nullif(rate, '') as double) as rate,
    form_quote,
    measure_quote,
    cast(lines as integer) as product_lines,
    url
from {{ source('stored', 'wto_notices') }}
