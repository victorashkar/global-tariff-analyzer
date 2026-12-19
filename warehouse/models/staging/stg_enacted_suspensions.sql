-- Each period one EU act suspends the application of a measures act (data/enacted/suspensions.csv): first and last
-- day, null when the suspension names no end (2026/1893 applies from 7 August 2026 with none).
select
    act as suspending_act,
    suspends as act,
    cast(suspended_from as date) as suspended_from,
    cast(nullif(suspended_until, '') as date) as suspended_until,
    quote,
    until_quote,
    until_act
from {{ source('stored', 'enacted_suspensions') }}
