-- One row per line of an annex of the EU's measures acts against US goods (data/enacted/lines.csv), with the date
-- its annex applies from (Article 2 of the act) and the act's own dates. A TARIC line of 10 digits (aircraft, 2025/1564
-- Annex XI) keeps its CN code of 8 digits in `code`, the digits the notices list.
select
    l.member,
    l.act,
    l.annex,
    l.code,
    nullif(l.taric, '') as taric,
    coalesce(nullif(l.taric, ''), l.code) as line,
    l.hs6,
    l.printed,
    cast(l.extra_rate as double) as extra_rate,
    cast(a.applies_from as date) as applies_from,
    a.rates_named,
    t.in_force_from,
    t.repealed_from
from {{ source('stored', 'enacted_lines') }} as l
join {{ source('stored', 'enacted_annexes') }} as a on a.act = l.act and a.annex = l.annex
join {{ ref('stg_enacted_acts') }} as t on t.act = l.act
