-- From the IMF's figure for US imports from a partner to the dollars of that partner's Comtrade codes, in seven
-- named bridges, every partner with both (int_reconciliation_inputs). Each bridge is in whole dollars, so the IMF
-- figure plus the seven is the codes exactly (the test reconciliation_bridges_sum_to_codes):
--
--   1 partner attribution   the Census customs value of places Comtrade counts inside the partner (partner_areas)
--   2 revision vintage      Comtrade's total at FOB less the IMF figure and the places above: the same US
--                           customs value, sent at different times (both say they may differ by timing)
--   3 valuation basis       Comtrade's total at CIF less at FOB: freight and insurance to the US port, which the
--                           IMF's US figure leaves out and every Comtrade value includes
--   4 chapter 98            minus Census's general imports CIF in HTS chapter 98 (special provisions: US goods
--                           returned, repairs abroad), which have no code in chapters 1 to 97
--   5 chapter 99 low value  minus Census's HTS 9999.95, its estimate of shipments below $2,000
--   6 chapter 99, other     minus the rest of Comtrade's chapter 99 beyond Census's chapters 98 and 99 today (a
--                           revision since Comtrade's copy, either way)
--   7 unexplained remainder the codes and Comtrade's chapter 99 less its total at CIF: what no stored figure explains
--
-- Bridges 4 to 6 add up to minus Comtrade's chapter 99, which is how the codes leave out goods the totals hold.
-- The reason a partner's codes and chapter 99 differ from the IMF is the largest of bridges 1, 2, 3 and 7 in
-- absolute dollars (is_reason). Once the codes are scaled to FOB (int_valuation_basis), bridge 3 is gone, and the
-- reason a partner still differs is the largest of bridges 1, 2 and 7 (is_reason_fob). The Airflow report task
-- writes the reason at CIF and the reason at FOB into coverage_report.csv.
with inputs as (
    select * from {{ ref('int_reconciliation_inputs') }}
),

bridges as (
    select partner, 1 as step, 'partner_attribution' as bridge, attributed_usd as usd from inputs
    union all
    select partner, 2, 'revision_vintage', fob_usd - imf_usd - attributed_usd from inputs
    union all
    select partner, 3, 'valuation_basis', cif_usd - fob_usd from inputs
    union all
    select partner, 4, 'chapter_98', - census_chapter98_usd from inputs
    union all
    select partner, 5, 'chapter_99_low_value', - census_chapter99_usd from inputs
    union all
    select partner, 6, 'chapter_99_other', census_chapter98_usd + census_chapter99_usd - chapter99_usd from inputs
    union all
    select partner, 7, 'unexplained_remainder', codes_usd + chapter99_usd - cif_usd from inputs
),

ranked as (
    select
        b.*,
        row_number() over (
            partition by b.partner
            order by case when b.step in (1, 2, 3, 7) then 0 else 1 end, abs(b.usd) desc, b.step
        ) as place,
        row_number() over (
            partition by b.partner
            order by case when b.step in (1, 2, 7) then 0 else 1 end, abs(b.usd) desc, b.step
        ) as place_fob
    from bridges as b
)

select
    r.partner,
    i.year,
    r.step,
    r.bridge,
    case r.bridge
        when 'partner_attribution' then 'Partner attribution'
        when 'revision_vintage' then 'Revision vintage'
        when 'valuation_basis' then 'Valuation basis (CIF less customs value)'
        when 'chapter_98' then 'HTS chapter 98 special provisions'
        when 'chapter_99_low_value' then 'HTS 9999.95 low-value estimate'
        when 'chapter_99_other' then 'Rest of Comtrade chapter 99'
        else 'Unexplained remainder'
    end as label,
    cast(r.usd as bigint) as usd,
    cast(i.imf_usd + coalesce(sum(r.usd) over (
        partition by r.partner order by r.step rows between unbounded preceding and 1 preceding), 0) as bigint)
        as start_usd,
    cast(i.imf_usd + sum(r.usd) over (
        partition by r.partner order by r.step rows between unbounded preceding and current row) as bigint) as end_usd,
    cast(i.imf_usd as bigint) as imf_usd,
    cast(i.codes_usd as bigint) as codes_usd,
    cast(i.chapter99_usd as bigint) as chapter99_usd,
    cast(i.codes_usd + i.chapter99_usd as bigint) as comtrade_usd,
    r.place = 1 as is_reason,
    r.place_fob = 1 as is_reason_fob,
    case r.bridge
        when 'partner_attribution' then i.attributed_places
        when 'valuation_basis' then case when i.has_comtrade_total then null else 'no Comtrade total stored' end
        when 'chapter_99_other' then case when i.has_chapter99 then null else 'no Comtrade chapter 99 stored' end
    end as note,
    cast(i.census_customs_usd as bigint) as census_customs_usd,
    cast(i.census_charges_usd as bigint) as census_charges_usd,
    cast(i.census_consumption_usd as bigint) as census_consumption_usd
from ranked as r
join inputs as i on i.partner = r.partner
