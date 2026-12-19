-- The EU's implementing regulations of measures against US goods and the ones suspending them
-- (data/enacted/acts.csv): one row per act, the day it entered into force and, for a repealed act, the day the act
-- repealing it entered into force (2025/778, repealed by Article 4 of 2025/1564 from 25 July 2025).
select
    member,
    act,
    celex,
    kind,
    title,
    cast(adopted as date) as adopted,
    cast(published as date) as published,
    cast(in_force_from as date) as in_force_from,
    nullif(repealed_by, '') as repealed_by,
    cast(nullif(repealed_from, '') as date) as repealed_from,
    nullif(repeal_quote, '') as repeal_quote,
    url
from {{ source('stored', 'enacted_acts') }}
