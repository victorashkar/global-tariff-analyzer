-- Ninth fact of the Tableau extract: per place whose WTO Schedule was read line by line and product group, the lines
-- by how they are bound, the simple and trade-weighted bound averages, WITS's MFN averages and both overhangs, from
-- the mart bound_rates_by_group of this build. Two products make the trade-weighted figures add over any set of rows
-- (a sum over a sum, never an average of averages):
--   bound_rated_usd   bound_weighted x weighted_usd: SUM(bound_rated_usd) / SUM(weighted_usd) is the trade-weighted
--                     bound rate of the rows taken together
--   mfn_rated_kusd    mfn_weighted_us x us_imports_kusd, and mfn_weight_kusd the imports it rests on, on rows with
--                     both a trade-weighted bound rate and an MFN rate on US goods: SUM(mfn_rated_kusd) /
--                     SUM(mfn_weight_kusd) is the MFN rate on US goods of the same rows, weighted as WITS weights it
-- The workbook's trade-weighted overhang is the difference, given where it is not negative and at most 1 dollar in 10
-- of matched_usd is on lines bound per unit (non_ad_valorem_usd), the rule of the mart's overhang_weighted.
-- direct_usd, correlated_usd and unmatched_usd split exports_usd by how each code found its line (directly, through
-- the correlation of the Schedule's HS edition to HS2022, not at all): SUM(correlated_usd) / SUM(exports_usd) is the
-- share matched through the correlation of any set of rows. merged_usd is the part of correlated_usd on merged codes
-- whose bounds differ, taken at the highest.
-- Where duties per 100 kg have ad valorem equivalents (Switzerland's, int_bound_unit_aves), the same with them counted:
--   ave_usd           US goods on lines per unit that have an equivalent, ave_reported_usd on the code's own reported
--                     weight and ave_fallback_usd on a heading's or an estimated one: SUM(ave_usd) / SUM(exports_usd)
--                     is the share of US goods with an equivalent of any set of rows
--   bound_ave_rated_usd, bound_ave_weight_usd   bound rate or equivalent x dollars, and the dollars, over the lines
--                     bound at a rate and those with an equivalent (bound_rated_usd and weighted_usd where there is
--                     none): their ratio is the trade-weighted bound rate with the equivalents counted
--   unconverted_usd   the dollars on lines per unit still without an equivalent, which the overhang with equivalents
--                     (overhang_weighted_ave) allows up to 1 dollar in 10 of matched_usd
--   mfn_ave_rated_kusd, mfn_ave_weight_kusd   mfn_rated_kusd and mfn_weight_kusd on the rows with a bound rate with
--                     equivalents
-- It joins tableau_countries (place_iso3) and tableau_product_groups.
select
    place as place_iso3,
    schedule,
    product_group,
    year,
    lines,
    ad_valorem_lines,
    non_ad_valorem_lines,
    unbound_lines,
    bound_simple,
    exports_usd,
    matched_usd,
    weighted_usd,
    unbound_usd,
    non_ad_valorem_usd,
    bound_weighted,
    round(bound_weighted * weighted_usd, 2) as bound_rated_usd,
    mfn_year,
    mfn_simple,
    mfn_weighted_us,
    us_imports_kusd,
    case when bound_weighted is not null then round(mfn_weighted_us * us_imports_kusd, 4) end as mfn_rated_kusd,
    case when bound_weighted is not null and mfn_weighted_us is not null then us_imports_kusd end as mfn_weight_kusd,
    binding,
    gap_simple,
    gap_weighted,
    overhang_simple,
    overhang_weighted,
    direct_usd,
    correlated_usd,
    unmatched_usd,
    merged_usd,
    bound_weighted_direct,
    ave_usd,
    ave_reported_usd,
    round(ave_heading_usd + ave_estimated_usd, 2) as ave_fallback_usd,
    ave_share,
    ave_fallback_share,
    bound_weighted_ave,
    case when bound_weighted_ave is not null then round(bound_weighted_ave * (weighted_usd + ave_usd), 2)
         else round(bound_weighted * weighted_usd, 2) end as bound_ave_rated_usd,
    round(weighted_usd + ave_usd, 2) as bound_ave_weight_usd,
    round(non_ad_valorem_usd - ave_usd, 2) as unconverted_usd,
    case when coalesce(bound_weighted_ave, bound_weighted) is not null
         then round(mfn_weighted_us * us_imports_kusd, 4) end as mfn_ave_rated_kusd,
    case when coalesce(bound_weighted_ave, bound_weighted) is not null and mfn_weighted_us is not null
         then us_imports_kusd end as mfn_ave_weight_kusd,
    gap_weighted_ave,
    overhang_weighted_ave
from {{ ref('bound_rates_by_group') }}
where as_of = (select max(as_of) from {{ ref('bound_rates_by_group') }})
