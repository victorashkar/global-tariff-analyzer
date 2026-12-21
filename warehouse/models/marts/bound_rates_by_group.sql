-- Bound rates by the 16 WITS product groups (and 'All Products') for every place whose WTO Schedule was read line by
-- line (stg_wto_bound_lines), simple and trade-weighted, with the room under them.
--
--   lines, ad_valorem_lines, non_ad_valorem_lines, unbound_lines
--                       the Schedule's lines in the group, by how they are bound. Unbound lines have no ceiling;
--                       non ad valorem ones (a duty per unit, compound or mixed) have no rate to average. Both are
--                       counted here and kept out of both averages.
--   bound_simple        the mean bound rate of the ad valorem lines, each line once
--   exports_usd         what the place buys from the US in the group (US exports, UN Comtrade, FOB)
--   matched_usd         the part put on a line of the Schedule (int_bound_trade_lines): directly, under a code the
--                       Schedule prints, each code's dollars shared evenly among its lines; or through the correlation
--                       of the Schedule's HS edition to HS2022 (stg_hs_chains), under a code it does not print
--   direct_usd, correlated_usd, unmatched_usd
--                       what the place buys matched directly, through the correlation and not at all (they add up to
--                       exports_usd), and direct_share, correlated_share, unmatched_share the same in percent of it
--   merged_usd          of correlated_usd, the dollars on codes several printed codes with different bounds merged
--                       into: taken at the highest bound ('merged, bounds differ')
--   weighted_usd        the dollars on ad valorem lines; unbound_usd and non_ad_valorem_usd the rest of matched_usd
--   bound_weighted      sum(line dollars x bound rate) / weighted_usd: the ceiling on what the place really buys
--   bound_weighted_direct  the same over the directly matched dollars alone: the figure before the correlation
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
--   ave_usd             of non_ad_valorem_usd, the dollars on lines bound per 100 kg that have an ad valorem
--                       equivalent (int_bound_unit_aves: Switzerland's), and ave_reported_usd, ave_heading_usd and
--                       ave_estimated_usd the same by the basis of the unit value (the code's own reported weight;
--                       its heading's, TN/MA/20 paragraph 13(b); the code's weight as Comtrade estimates it)
--   ave_share           100 x ave_usd / exports_usd: the share of US goods whose duty per unit has an equivalent, and
--                       ave_fallback_share the part of it on a heading's or an estimated weight
--   bound_weighted_ave  sum(line dollars x bound rate or AVE) / (weighted_usd + ave_usd): the trade-weighted bound rate
--                       with the equivalents counted, and bound_weighted_ave_reported the same with only the reported
--                       ones; both null where no line has an equivalent
--   gap_weighted_ave    bound_weighted_ave - mfn_weighted_us, and overhang_weighted_ave it under overhang_weighted's
--                       rule, with the dollars on lines per unit still without an equivalent (non_ad_valorem_usd -
--                       ave_usd) in place of non_ad_valorem_usd, and a group counted as bound when any line is bound,
--                       at a rate or per 100 kg (a group of lines all bound per 100 kg is 'unbound' in `binding`,
--                       which counts the lines bound at a rate)
--
-- tariffatlas/spark/bound_rates.py computes the same columns up to bound_weighted_direct, and the test
-- bound_rates_match_the_spark_job holds the two together within 0.01; int_bound_unit_aves is held to the PySpark job
-- bound_unit_aves by int_bound_unit_aves_match_the_spark_job.
with line_counts as (
    select
        place, schedule, coalesce(product_group, 'All Products') as product_group,
        count(*) as lines,
        sum(case when kind = 'ad valorem' then 1 else 0 end) as ad_valorem_lines,
        sum(case when kind = 'non ad valorem' then 1 else 0 end) as non_ad_valorem_lines,
        sum(case when kind = 'unbound' then 1 else 0 end) as unbound_lines,
        avg(case when kind = 'ad valorem' then bound_rate end) as bound_simple
    from {{ ref('stg_wto_bound_lines') }}
    group by grouping sets ((place, schedule, product_group), (place, schedule))
),

-- Each line's dollars as a fixed-point number before they are added up: a sum of doubles depends on the order DuckDB
-- adds the rows in, which changes from run to run with its threads, and a total exactly on a half cent (Malta's Food
-- Products: $1,033,033.125 on ad valorem lines, a code's dollars shared among 8 lines) then rounds to either cent.
-- Summed as decimals the total is exact and rounds the same way every time.
line_dollars as (
    select
        t.place, t.product_group, t.matched, t.kind, t.differ, a.basis,
        cast(t.line_usd as decimal(38, 9)) as usd,
        cast(t.line_usd * t.bound_rate as decimal(38, 9)) as rated,
        case when t.kind = 'non ad valorem' and a.ave is not null then cast(t.line_usd as decimal(38, 9)) end
            as ave_usd,
        case when t.kind = 'non ad valorem' and a.ave is not null then cast(t.line_usd * a.ave as decimal(38, 9)) end
            as ave_rated
    from {{ ref('int_bound_trade_lines') }} as t
    left join {{ ref('int_bound_unit_aves') }} as a on a.place = t.place and a.hs6 = t.hs6 and a.line = t.line
),

dollars as (
    select
        place, coalesce(product_group, 'All Products') as product_group,
        sum(case when matched <> 'none' then usd else 0 end) as matched_usd,
        sum(case when matched = 'direct' then usd else 0 end) as direct_usd,
        sum(case when matched = 'correlation' then usd else 0 end) as correlated_usd,
        sum(case when matched = 'none' then usd else 0 end) as unmatched_usd,
        sum(case when differ = 1 then usd else 0 end) as merged_usd,
        sum(case when kind = 'ad valorem' then usd else 0 end) as weighted_usd,
        sum(case when kind = 'unbound' then usd else 0 end) as unbound_usd,
        sum(case when kind = 'non ad valorem' then usd else 0 end) as non_ad_valorem_usd,
        sum(case when kind = 'ad valorem' then rated else 0 end) as rated_usd,
        sum(case when kind = 'ad valorem' and matched = 'direct' then usd else 0 end) as weighted_direct_usd,
        sum(case when kind = 'ad valorem' and matched = 'direct' then rated else 0 end) as rated_direct_usd,
        sum(coalesce(ave_usd, 0)) as ave_usd,
        sum(case when basis = 'reported' then coalesce(ave_usd, 0) else 0 end) as ave_reported_usd,
        sum(case when basis = 'heading' then coalesce(ave_usd, 0) else 0 end) as ave_heading_usd,
        sum(case when basis = 'estimated' then coalesce(ave_usd, 0) else 0 end) as ave_estimated_usd,
        sum(coalesce(ave_rated, 0)) as ave_rated_usd,
        sum(case when basis = 'reported' then coalesce(ave_rated, 0) else 0 end) as ave_reported_rated_usd
    from line_dollars
    group by grouping sets ((place, product_group), (place))
),

line_groups as (
    select
        c.place, c.schedule, c.product_group, c.lines, c.ad_valorem_lines, c.non_ad_valorem_lines,
        c.unbound_lines, c.bound_simple,
        cast(coalesce(d.matched_usd, 0) as double) as matched_usd,
        cast(coalesce(d.direct_usd, 0) as double) as direct_usd,
        cast(coalesce(d.correlated_usd, 0) as double) as correlated_usd,
        cast(coalesce(d.unmatched_usd, 0) as double) as unmatched_usd,
        cast(coalesce(d.merged_usd, 0) as double) as merged_usd,
        cast(coalesce(d.weighted_usd, 0) as double) as weighted_usd,
        cast(coalesce(d.unbound_usd, 0) as double) as unbound_usd,
        cast(coalesce(d.non_ad_valorem_usd, 0) as double) as non_ad_valorem_usd,
        cast(coalesce(d.rated_usd, 0) as double) as rated_usd,
        cast(coalesce(d.weighted_direct_usd, 0) as double) as weighted_direct_usd,
        cast(coalesce(d.rated_direct_usd, 0) as double) as rated_direct_usd,
        cast(coalesce(d.ave_usd, 0) as double) as ave_usd,
        cast(coalesce(d.ave_reported_usd, 0) as double) as ave_reported_usd,
        cast(coalesce(d.ave_heading_usd, 0) as double) as ave_heading_usd,
        cast(coalesce(d.ave_estimated_usd, 0) as double) as ave_estimated_usd,
        cast(coalesce(d.ave_rated_usd, 0) as double) as ave_rated_usd,
        cast(coalesce(d.ave_reported_rated_usd, 0) as double) as ave_reported_rated_usd,
        cast(coalesce(d.rated_usd, 0) + coalesce(d.ave_rated_usd, 0) as double) as rated_with_aves_usd,
        cast(coalesce(d.rated_usd, 0) + coalesce(d.ave_reported_rated_usd, 0) as double) as rated_with_reported_usd
    from line_counts as c
    left join dollars as d on d.place = c.place and d.product_group = c.product_group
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
        g.direct_usd, g.correlated_usd, g.unmatched_usd, g.merged_usd,
        case when g.weighted_direct_usd > 0 then g.rated_direct_usd / g.weighted_direct_usd end
            as bound_weighted_direct,
        g.ave_usd, g.ave_reported_usd, g.ave_heading_usd, g.ave_estimated_usd,
        case when g.ave_usd > 0 then g.rated_with_aves_usd / (g.weighted_usd + g.ave_usd) end as bound_weighted_ave,
        case when g.ave_reported_usd > 0
             then g.rated_with_reported_usd / (g.weighted_usd + g.ave_reported_usd) end as bound_weighted_ave_reported,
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
        bound_weighted - mfn_weighted_us as gap_weighted,
        bound_weighted_ave - mfn_weighted_us as gap_weighted_ave
    from grouped
),

as_of as (
    select cast(greatest(cast({{ json_field('bound_lines', 'retrieved') }} as date),
                         cast({{ json_field('us_exports', 'retrieved') }} as date),
                         cast({{ json_field('wits', 'retrieved') }} as date),
                         cast({{ json_field('hs_correlation', 'retrieved') }} as date),
                         cast({{ json_field('bound_unit_aves', 'retrieved') }} as date)) as date) as as_of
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
    round(j.direct_usd, 2) as direct_usd,
    round(j.correlated_usd, 2) as correlated_usd,
    round(j.unmatched_usd, 2) as unmatched_usd,
    round(j.merged_usd, 2) as merged_usd,
    case when j.exports_usd > 0 then round(100 * j.direct_usd / j.exports_usd, 4) end as direct_share,
    case when j.exports_usd > 0 then round(100 * j.correlated_usd / j.exports_usd, 4) end as correlated_share,
    case when j.exports_usd > 0 then round(100 * j.unmatched_usd / j.exports_usd, 4) end as unmatched_share,
    round(j.bound_weighted_direct, 6) as bound_weighted_direct,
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
         and j.non_ad_valorem_usd * 10 <= j.matched_usd then round(j.gap_weighted, 6) end as overhang_weighted,
    round(j.ave_usd, 2) as ave_usd,
    round(j.ave_reported_usd, 2) as ave_reported_usd,
    round(j.ave_heading_usd, 2) as ave_heading_usd,
    round(j.ave_estimated_usd, 2) as ave_estimated_usd,
    case when j.exports_usd > 0 then round(100 * j.ave_usd / j.exports_usd, 4) end as ave_share,
    case when j.exports_usd > 0
         then round(100 * (j.ave_heading_usd + j.ave_estimated_usd) / j.exports_usd, 4) end as ave_fallback_share,
    round(j.bound_weighted_ave, 6) as bound_weighted_ave,
    round(j.bound_weighted_ave_reported, 6) as bound_weighted_ave_reported,
    round(j.gap_weighted_ave, 6) as gap_weighted_ave,
    case when j.mfn_simple is not null and j.unbound_lines < j.lines and j.gap_weighted_ave >= 0
         and (j.non_ad_valorem_usd - j.ave_usd) * 10 <= j.matched_usd then round(j.gap_weighted_ave, 6) end
        as overhang_weighted_ave
from judged as j
cross join as_of as a
order by j.place, j.product_group
