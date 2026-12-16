-- The USMCA claimed share of usmca_claimed_share read over windows of months instead of every month pooled.
-- Canada's claims fell from 84.4% of its trade in December 2025 to 69.4% in October 2026: a share pooling the
-- 19 months held gives the high months of 2025 as much say as the latest, overstates how much of today's trade
-- escapes the country-wide duty and so understates the duty. The windows (macros/month_windows.sql):
--
--   'all months'        every month, weight 1 (the same sums as usmca_claimed_share; a test checks it)
--   'latest 12 months'  the latest 12 months, weight 1; the country page's scenario uses this one
--   'weighted'          every month, weight 0.5 ^ (months before the latest / 6)
--
-- weighting states the rule in words. Each part's months (a code, or in the chapters of usmca_line_chapters a 10-digit line of
-- it: int_usmca_claims_parts) are weighed first, then the codes are added up by scope
-- (int_usmca_scopes) and WITS product group, as usmca_claimed_share adds up its pooled sums. The dollar columns
-- are the weighted sums (plain dollars in the first two windows; in 'weighted', dollars times each month's
-- weight). claimed_share = claimed_usd / imports_usd is a weighted average of the monthly shares, so it lies
-- between the lowest and the highest share of a month the window takes in: min_month_share and max_month_share
-- (months with imports of at least a dollar), given for the scopes 'all' and 'note52' from
-- int_usmca_claims_by_month; latest_month_share is that of the latest month.
--
-- Scopes as in usmca_claimed_share, plus 'A+B', the trade off both lists of a pair of live lists, which a
-- scenario with two product lists reads.
with months as (
    select distinct year, month,
           {{ months_apart(month_start('year', 'month'), "max(" ~ month_start('year', 'month') ~ ") over ()") }}
               as months_back
    from {{ ref('usmca_claims_monthly') }}
),

weights as (
    {% for window in month_windows() -%}
    select '{{ window }}' as window_name, '{{ month_window_rule(window) }}' as weighting,
           year, month, months_back, {{ month_window_weight(window, 'months_back') }} as weight
    from months
    {% if not loop.last %}union all{% endif %}
    {% endfor %}
),

span as (
    select
        window_name,
        min(year * 100 + month) as first_month,
        max(year * 100 + month) as last_month,
        count(*) as months_taken
    from weights
    where weight > 0
    group by window_name
),

codes as (
    select
        w.window_name, w.weighting, m.partner, m.hs6, m.part,
        {{ ordered_sum('m.imports_usd * w.weight', 'm.year, m.month') }} as imports_usd,
        {{ ordered_sum('m.claimed_usd * w.weight', 'm.year, m.month') }} as claimed_usd,
        {{ ordered_sum('m.claimed_dutiable_usd * w.weight', 'm.year, m.month') }} as claimed_dutiable_usd,
        {{ ordered_sum('m.program_free_usd * w.weight', 'm.year, m.month') }} as program_free_usd,
        {{ ordered_sum('m.dutiable_usd * w.weight', 'm.year, m.month') }} as dutiable_usd
    from {{ ref('int_usmca_claims_parts') }} as m
    join weights as w on w.year = m.year and w.month = m.month and w.weight > 0
    where substr(m.hs6, 1, 2) <= '97'
    group by w.window_name, w.weighting, m.partner, m.hs6, m.part
),

-- The codes added up by scope and group. A scope keeps most codes of 842,555 rows per window, so the sums are taken
-- in decimal(38, 6): exact, so the same in any order, without the sort an ordered floating-point sum needs (which
-- ran the 2,500 MB DuckDB of docker compose out of memory). Each term is rounded to a millionth of a dollar first.
grouped as (
    select
        c.window_name, c.weighting, s.partner, s.scope, s.list_key, s.what, g.product_group, g.first_chapter,
        sum(cast(c.imports_usd * s.kept as decimal(38, 6))) as imports_usd,
        sum(cast(c.claimed_usd * s.kept as decimal(38, 6))) as claimed_usd,
        sum(cast(c.claimed_dutiable_usd * s.kept as decimal(38, 6))) as claimed_dutiable_usd,
        sum(cast(c.program_free_usd * s.kept as decimal(38, 6))) as program_free_usd,
        sum(cast(c.dutiable_usd * s.kept as decimal(38, 6))) as dutiable_usd
    from codes as c
    join {{ ref('int_usmca_scopes') }} as s on s.partner = c.partner and s.part = c.part
    join {{ ref('wits_groups') }} as g on substr(c.hs6, 1, 2) between g.first_chapter and g.last_chapter
    group by c.window_name, c.weighting, s.partner, s.scope, s.list_key, s.what, g.product_group, g.first_chapter
),

monthly_range as (
    select
        w.window_name, m.partner, m.scope, m.product_group,
        min(case when m.imports_usd >= 1 then m.claimed_usd / m.imports_usd end) as min_month_share,
        max(case when m.imports_usd >= 1 then m.claimed_usd / m.imports_usd end) as max_month_share,
        max(case when m.months_back = 0 and m.imports_usd >= 1 then m.claimed_usd / m.imports_usd end)
            as latest_month_share
    from {{ ref('int_usmca_claims_by_month') }} as m
    join weights as w on w.year = m.year and w.month = m.month and w.weight > 0
    group by w.window_name, m.partner, m.scope, m.product_group
),

as_of as (
    select
        cast(greatest(cast({{ json_field('census', 'retrieved') }} as date),
                      cast({{ json_field('lists', 'retrieved') }} as date)) as date) as as_of
    from {{ source('stored', 'manifest') }}
)

select
    a.as_of,
    g.window_name,
    g.weighting,
    cast(cast(floor(p.first_month / 100) as integer) as varchar) || '-'
        || lpad(cast(mod(p.first_month, 100) as varchar), 2, '0') || ' to '
        || cast(cast(floor(p.last_month / 100) as integer) as varchar) || '-'
        || lpad(cast(mod(p.last_month, 100) as varchar), 2, '0') as months,
    p.months_taken,
    g.partner, g.scope, g.list_key, g.what, g.product_group,
    round(cast(g.imports_usd as double), 2) as imports_usd,
    round(cast(g.claimed_usd as double), 2) as claimed_usd,
    round(cast(g.claimed_dutiable_usd as double), 2) as claimed_dutiable_usd,
    round(cast(g.program_free_usd as double), 2) as program_free_usd,
    round(cast(g.dutiable_usd as double), 2) as dutiable_usd,
    round(case when g.imports_usd > 0 then cast(g.claimed_usd as double) / cast(g.imports_usd as double) end, 9) as claimed_share,
    round(case when g.imports_usd > 0 then cast(g.program_free_usd as double) / cast(g.imports_usd as double) end, 9) as program_free_share,
    round(r.min_month_share, 9) as min_month_share,
    round(r.max_month_share, 9) as max_month_share,
    round(r.latest_month_share, 9) as latest_month_share
from grouped as g
join span as p on p.window_name = g.window_name
left join monthly_range as r
  on r.window_name = g.window_name and r.partner = g.partner and r.scope = g.scope
 and r.product_group = g.product_group
cross join as_of as a
where round(cast(g.imports_usd as double), 2) > 0
order by g.partner, g.scope, g.first_chapter, g.window_name
