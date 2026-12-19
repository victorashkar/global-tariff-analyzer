{{ config(materialized='table') }}
-- Each 10-digit line Canada or Mexico sold the US in any month usmca_claims_monthly_hts10 holds, and each line of
-- int_usmca_note52_split_lines (a code outside those chapters that note 52 lists only in part), once for every
-- product list (stg_lists, by heading) that names it: an entry of the list (stg_list_codes, of 2, 4, 6, 8 or 10
-- digits) is a prefix of the line's number. A list whose note leaves out the codes of other lists
-- (stg_lists.excludes: note 38(j)'s certified truck parts are not the parts of 38(i) nor of 33(g)) does not name
-- the lines those lists name. This is the rule of int_list_units, applied to the line itself instead of to an
-- even split of its 6-digit code over the subheadings: 7326.90.86.88 (other articles of steel) is on the steel
-- derivatives of 9903.82.02 (entry 7326.90.8688) and 7326.90.86.60 (ladders) is not, where by code each would
-- carry the same share of 7326.90.
--
-- The marks are taken at every build, not stored in the incremental model, so a list the schedule amends later
-- (note 16(c) added 407 derivative codes in August 2025) marks every month's lines again by its entries as they
-- now read. int_usmca_hts10_lines turns these rows into one row per line with a flag per list family, and
-- int_usmca_scopes keeps or drops each line in each scope by them.
with lines as (
    select distinct partner, hts10 from {{ ref('usmca_claims_monthly_hts10') }}
    union
    select partner, hts10 from {{ ref('int_usmca_note52_split_lines') }}
),

line_prefixes as (
    select partner, hts10, substr(hts10, 1, 2) as prefix from lines
    union all select partner, hts10, substr(hts10, 1, 4) from lines
    union all select partner, hts10, substr(hts10, 1, 6) from lines
    union all select partner, hts10, substr(hts10, 1, 8) from lines
    union all select partner, hts10, hts10 from lines
),

named as (
    select distinct p.partner, p.hts10, c.heading
    from line_prefixes as p
    join {{ ref('stg_list_codes') }} as c on c.hts_prefix = p.prefix
)

select n.partner, n.hts10, n.heading
from named as n
where not exists (
    select 1
    from {{ ref('stg_lists') }} as l
    join named as o on o.partner = n.partner and o.hts10 = n.hts10 and {{ has_word('l.excludes', 'o.heading') }}
    where l.heading = n.heading and l.excludes <> ''
)
