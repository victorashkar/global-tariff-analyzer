-- Every tariff line of the WTO Schedules read (data/wto/bound_lines.csv, the Consolidated Tariff Schedules), with
-- the places on the map its Schedule applies to (data/wto/bound_places.csv: the EU's Schedule, EUN, to each of its
-- 27 members) and the WITS product group of its chapter. A line is ad valorem (bound_rate, in percent), non ad
-- valorem (a duty per unit, compound or mixed: no rate) or unbound (no ceiling: no rate).
select
    p.place,
    l.schedule,
    l.part,
    l.line,
    l.hs6,
    g.product_group,
    l.bound_text,
    l.kind,
    -- A number in Snowflake's typed raw.bound_lines (infra/), text in DuckDB's read of the file: one cast for both.
    cast(nullif(cast(l.bound_rate as varchar), '') as double) as bound_rate
from {{ source('stored', 'bound_lines') }} as l
join {{ source('stored', 'bound_places') }} as p on p.schedule = l.schedule
join {{ ref('wits_groups') }} as g on substr(l.line, 1, 2) between g.first_chapter and g.last_chapter
