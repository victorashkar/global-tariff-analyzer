-- The Spark step covered_shares_hts10's shares of note 52's lists by code for Canada and Mexico
-- (data/comtrade/covered_share_codes.csv): every code of their Comtrade trade of the latest year, marked by its basis,
-- '10-digit lines' (the listed share is the dollars of the code's listed 10-digit lines over all its lines in Census's
-- latest 12 months) or 'even split' (listed subheadings over subheadings), with the even split beside it. The test
-- covered_share_codes_match_the_dbt_lines holds the line shares to int_note52_code_shares.
select
    partner,
    cast(year as integer) as year,
    heading,
    hs6,
    basis,
    cast(imports_usd as double) as imports_usd,
    cast(subheadings as integer) as subheadings,
    cast(listed_subheadings as integer) as listed_subheadings,
    cast(even_listed_share as double) as even_listed_share,
    cast(lines as integer) as lines,
    cast(line_usd as double) as line_usd,
    cast(line_listed_usd as double) as line_listed_usd,
    cast(nullif(cast(line_listed_share as varchar), '') as double) as line_listed_share,
    cast(listed_share as double) as listed_share,
    cast(conditional_share as double) as conditional_share,
    first_month,
    last_month
from {{ source('stored', 'covered_share_codes') }}
