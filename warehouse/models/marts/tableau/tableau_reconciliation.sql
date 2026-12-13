-- Sixth fact of the Tableau extract: each partner's steps from the IMF's figure for US imports to its Comtrade
-- codes, from the mart comtrade_imf_reconciliation of this build. One row per partner and bridge, with where the
-- step starts and ends, so a Gantt bar from end_usd back by usd draws the waterfall. It joins tableau_countries.
select
    partner as partner_iso3,
    year,
    step,
    bridge,
    label,
    usd,
    start_usd,
    end_usd,
    imf_usd,
    codes_usd,
    chapter99_usd,
    comtrade_usd,
    is_reason,
    note
from {{ ref('comtrade_imf_reconciliation') }}
