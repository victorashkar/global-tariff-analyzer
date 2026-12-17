-- Per notice, place and 6-digit code the notice lists (one of its 8-digit lines printed), how much of the code the
-- printed lines really hold in the place's imports from the US by CN line (stg_eurostat_cn8):
--
--   lines, listed_lines     the code's CN lines with trade, and those the notice prints
--   imports_eur             their euros
--   listed_eur              the euros of the printed lines
--   rated_eur               the euros of duty the notice's rates put on them (rate x euros / 100; an unrated line
--                           adds nothing and is counted in unrated_lines)
--   listed_share            listed_eur / imports_eur
--
-- Only codes with imports above 0 have a row: the mart counts a listed code without one whole, the 6-digit match.
-- The Spark job tariffatlas/spark/eu_listed_lines.py writes the same rows to data/eurostat/listed_codes.csv.
with printed as (
    select symbol, member, code as cn8, max(extra_rate) as extra_rate
    from {{ ref('stg_wto_notice_lines') }}
    group by symbol, member, code
),

listed_codes as (
    select distinct symbol, member, hs6
    from {{ ref('stg_wto_notice_lines') }}
),

lines as (
    select c.symbol, c.member, m.iso3 as partner, l.year, l.hs6, l.cn8, l.value_eur,
           p.cn8 is not null as is_printed, p.extra_rate
    from listed_codes as c
    join {{ ref('notifying_members') }} as m on m.member = c.member
    join {{ ref('stg_eurostat_cn8') }} as l on l.partner = m.iso3 and l.hs6 = c.hs6
    left join printed as p on p.symbol = c.symbol and p.cn8 = l.cn8
    where l.value_eur > 0
)

select
    symbol,
    member,
    partner,
    year,
    hs6,
    count(*) as lines,
    count(case when is_printed then 1 end) as listed_lines,
    count(case when is_printed and extra_rate is null then 1 end) as unrated_lines,
    {{ ordered_sum('value_eur', 'cn8') }} as imports_eur,
    {{ ordered_sum('case when is_printed then value_eur else 0.0 end', 'cn8') }} as listed_eur,
    {{ ordered_sum('case when is_printed then value_eur * coalesce(extra_rate, 0.0) / 100 else 0.0 end', 'cn8') }}
        as rated_eur,
    {{ ordered_sum('case when is_printed then value_eur else 0.0 end', 'cn8') }}
        / {{ ordered_sum('value_eur', 'cn8') }} as listed_share
from lines
group by symbol, member, partner, year, hs6
