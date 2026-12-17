-- Bound rates by the 16 WITS product groups (and 'All Products') for every place whose WTO Schedule was read line by
-- line (stg_wto_bound_lines), simple and trade-weighted, with the room under them.
--
--   lines, ad_valorem_lines, non_ad_valorem_lines, unbound_lines
--                       the Schedule's lines in the group, by how they are bound. Unbound lines have no ceiling;
--                       non ad valorem ones (a duty per unit, compound or mixed) have no rate to average. Both are
--                       counted here and kept out of both averages.
--   bound_simple        the mean bound rate of the ad valorem lines, each line once
--   exports_usd         what the place buys from the US in the group (US exports, UN Comtrade, FOB)
--   matched_usd         the part under codes the Schedule prints; each code's dollars are shared evenly among its
--                       lines (a code the Schedule does not print is unbound or in another edition of the HS)
--   weighted_usd        the dollars on ad valorem lines; unbound_usd and non_ad_valorem_usd the rest of matched_usd
--   bound_weighted      sum(line dollars x bound rate) / weighted_usd: the ceiling on what the place really buys
--   mfn_simple          WITS's MFN simple average of the group (partner: the world), and mfn_year its year
--   mfn_weighted_us     WITS's MFN average on goods from the US, weighted by the place's imports from the US
--                       (us_imports_kusd, thousands of dollars, as WITS gives them)
--   binding             'fully bound' (at most 1 line in 100 unbound), 'partly bound' (more), 'unbound' (no line
--                       bound at a rate) or 'no applied rate' (WITS has no MFN average of the group)
--   gap_simple          bound_simple - mfn_simple, and gap_weighted bound_weighted - mfn_weighted_us, whatever their
--                       sign
--   overhang_simple     gap_simple, given when the group is fully or partly bound, the gap is not negative and at
--                       most 1 line in 10 is bound per unit. Bindings forbid an applied rate above the bound one line
--                       by line, so a negative gap says the two averages are not taken alike (WITS's MFN averages
--                       count duties per unit at their ad valorem equivalents, over its own lines of a later HS
--                       edition); many lines per unit say the same before the sign does.
--   overhang_weighted   gap_weighted under the same rule, with the dollars on lines bound per unit (at most 1 in 10
--                       of matched_usd) in place of the lines: how many points the place could add, on average over
--                       what it buys from the US, before reaching its bindings. For a partly bound group both are
--                       the room on its bound lines, with the unbound ones counted beside it.
--
-- tariffatlas/spark/bound_rates.py computes the same columns up to bound_weighted, and the test
-- bound_rates_match_the_spark_job holds the two together within 0.01.
with lines as (
    select l.*, count(*) over (partition by l.place, l.hs6) as code_lines
    from {{ ref('stg_wto_bound_lines') }} as l
),

valued as (
    select
        l.place, l.schedule, l.product_group, l.line, l.kind, l.bound_rate,
        coalesce(e.value_usd / l.code_lines, 0) as line_usd
    from lines as l
    left join {{ ref('stg_us_exports_bound') }} as e on e.place = l.place and e.hs6 = l.hs6
),

line_groups as (
    select
        place, schedule, coalesce(product_group, 'All Products') as product_group,
        count(*) as lines,
        sum(case when kind = 'ad valorem' then 1 else 0 end) as ad_valorem_lines,
        sum(case when kind = 'non ad valorem' then 1 else 0 end) as non_ad_valorem_lines,
        sum(case when kind = 'unbound' then 1 else 0 end) as unbound_lines,
        avg(case when kind = 'ad valorem' then bound_rate end) as bound_simple,
        sum(line_usd) as matched_usd,
        sum(case when kind = 'ad valorem' then line_usd else 0 end) as weighted_usd,
        sum(case when kind = 'unbound' then line_usd else 0 end) as unbound_usd,
        sum(case when kind = 'non ad valorem' then line_usd else 0 end) as non_ad_valorem_usd,
        sum(case when kind = 'ad valorem' then line_usd * bound_rate else 0 end) as rated_usd
    from valued
    group by grouping sets ((place, schedule, product_group), (place, schedule))
),

trade as (
    select place, coalesce(product_group, 'All Products') as product_group, sum(value_usd) as exports_usd
    from {{ ref('stg_us_exports_bound') }}
    group by grouping sets ((place, product_group), (place))
),

trade_years as (
    select place, max(year) as year from {{ ref('stg_us_exports_bound') }} group by place
),

wits as (
    select
        reporter, "group" as product_group, partner, cast(year as integer) as year,
        cast(nullif(import_kusd, '') as double) as import_kusd,
        cast(nullif(mfn_simple, '') as double) as mfn_simple,
        cast(nullif(mfn_weighted, '') as double) as mfn_weighted
    from {{ source('stored', 'wits') }}
    where partner in ('WLD', 'USA')
),

grouped as (
    select
        g.place, g.schedule, y.year, g.product_group,
        g.lines, g.ad_valorem_lines, g.non_ad_valorem_lines, g.unbound_lines,
        g.bound_simple,
        coalesce(t.exports_usd, 0) as exports_usd,
        g.matched_usd, g.weighted_usd, g.unbound_usd, g.non_ad_valorem_usd,
        case when g.weighted_usd > 0 then g.rated_usd / g.weighted_usd end as bound_weighted,
        w.year as mfn_year,
        w.mfn_simple,
        u.mfn_weighted as mfn_weighted_us,
        u.import_kusd as us_imports_kusd
    from line_groups as g
    left join trade as t on t.place = g.place and t.product_group = g.product_group
    left join trade_years as y on y.place = g.place
    left join wits as w on w.reporter = g.place and w.product_group = g.product_group and w.partner = 'WLD'
    left join wits as u on u.reporter = g.place and u.product_group = g.product_group and u.partner = 'USA'
),

judged as (
    select
        *,
        case
            when ad_valorem_lines = 0 then 'unbound'
            when mfn_simple is null then 'no applied rate'
            when unbound_lines * 100 > lines then 'partly bound'
            else 'fully bound'
        end as binding,
        bound_simple - mfn_simple as gap_simple,
        bound_weighted - mfn_weighted_us as gap_weighted
    from grouped
),

as_of as (
    select cast(greatest(cast({{ json_field('bound_lines', 'retrieved') }} as date),
                         cast({{ json_field('us_exports', 'retrieved') }} as date),
                         cast({{ json_field('wits', 'retrieved') }} as date)) as date) as as_of
    from {{ source('stored', 'manifest') }}
)

select
    a.as_of,
    j.place,
    j.schedule,
    j.year,
    j.product_group,
    cast(j.lines as integer) as lines,
    cast(j.ad_valorem_lines as integer) as ad_valorem_lines,
    cast(j.non_ad_valorem_lines as integer) as non_ad_valorem_lines,
    cast(j.unbound_lines as integer) as unbound_lines,
    round(j.bound_simple, 6) as bound_simple,
    round(j.exports_usd, 2) as exports_usd,
    round(j.matched_usd, 2) as matched_usd,
    round(j.weighted_usd, 2) as weighted_usd,
    round(j.unbound_usd, 2) as unbound_usd,
    round(j.non_ad_valorem_usd, 2) as non_ad_valorem_usd,
    round(j.bound_weighted, 6) as bound_weighted,
    j.mfn_year,
    j.mfn_simple,
    j.mfn_weighted_us,
    j.us_imports_kusd,
    j.binding,
    round(j.gap_simple, 6) as gap_simple,
    round(j.gap_weighted, 6) as gap_weighted,
    case when j.binding in ('fully bound', 'partly bound') and j.gap_simple >= 0
         and j.non_ad_valorem_lines * 10 <= j.lines then round(j.gap_simple, 6) end as overhang_simple,
    case when j.binding in ('fully bound', 'partly bound') and j.gap_weighted >= 0
         and j.non_ad_valorem_usd * 10 <= j.matched_usd then round(j.gap_weighted, 6) end as overhang_weighted
from judged as j
cross join as_of as a
order by j.place, j.product_group
