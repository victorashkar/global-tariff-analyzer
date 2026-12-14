-- Each partner's seven bridges step from the IMF figure to its Comtrade codes to the dollar: the IMF figure plus
-- the bridges is the codes, the last step ends on the codes, each step starts where the one before ended, bridges 4
-- to 6 are minus Comtrade's chapter 99, and exactly one bridge is the reason (and one
-- of bridges 1, 2 and 7 the reason at FOB). Rows returned fail.
with partners as (
    select partner, max(imf_usd) as imf_usd, max(codes_usd) as codes_usd, max(chapter99_usd) as chapter99_usd,
           sum(usd) as bridged_usd, count(*) as bridges,
           sum(case when step between 4 and 6 then usd else 0 end) as chapters_usd,
           sum(case when is_reason then 1 else 0 end) as reasons,
           sum(case when is_reason_fob then 1 else 0 end) as reasons_fob,
           max(case when is_reason_fob and step not in (1, 2, 7) then 1 else 0 end) as fob_reason_off_bridge,
           max(case when step = 7 then end_usd end) as last_end_usd
    from {{ ref('comtrade_imf_reconciliation') }}
    group by partner
)

select partner, 'the bridges do not add up from the IMF figure to the codes' as problem
from partners where imf_usd + bridged_usd <> codes_usd or last_end_usd <> codes_usd
union all
select partner, 'not seven bridges' from partners where bridges <> 7
union all
select partner, 'chapters 98 and 99 are not minus Comtrade chapter 99' from partners where chapters_usd <> - chapter99_usd
union all
select partner, 'not one reason' from partners where reasons <> 1
union all
select partner, 'not one reason at FOB among bridges 1, 2 and 7' from partners
where reasons_fob <> 1 or fob_reason_off_bridge = 1
union all
select a.partner, 'step ' || cast(a.step as varchar) || ' does not start where the step before ended'
from {{ ref('comtrade_imf_reconciliation') }} as a
join {{ ref('comtrade_imf_reconciliation') }} as b on b.partner = a.partner and b.step = a.step - 1
where a.start_usd <> b.end_usd
