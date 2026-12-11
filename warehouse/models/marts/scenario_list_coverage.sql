-- How much of each partner's US imports, per WITS product group, the code list of each product-list heading
-- really names: the dollars and the share. A scenario applies the heading's duty to that share only.
--
-- Trade is known by 6-digit code; the lists name codes of 4, 6, 8 or 10 digits. As in the covered shares of
-- notes 50 and 52 (tariffatlas/sql/exempt_trade.sql), a 6-digit code's trade is split evenly over its 8-digit
-- subheadings, and further:
--
--   a subheading is named whole   when a list entry of 4, 6 or 8 digits is one of its prefixes   share 1
--   a subheading is named in part when entries of 10 digits name some of its statistical lines:
--                                 share = lines named / lines it has
--   otherwise                                                                                    share 0
--   a 6-digit code with no subheading in chapters 1 to 97 counts as named when a 4- or 6-digit entry is its
--   prefix.
--
--   code share     = average of its subheadings' shares
--   covered_usd    = sum over the group's codes of value_usd * code share
--   covered_share  = covered_usd / imports_usd
--
-- The sums are ordered by code, so that floating point gives the same cents on every run (CI rebuilds the
-- committed CSV and fails on any difference).
--
-- A heading that names countries (the Section 301 lists name China) reaches only those partners; one that
-- names none reaches every partner. The heading's status and rate come from stg_headings.
with lists as (
    select
        l.list_key, l.heading, l.note, l.subdivision, l.what,
        h.rate_kind, h.points, h.countries, h.program_id, h.program_name, h.status
    from {{ ref('stg_lists') }} as l
    join {{ ref('stg_headings') }} as h on h.htsno = l.heading
),

partners as (
    select distinct partner, year from {{ ref('stg_code_trade') }}
),

reach as (
    select l.*, p.partner, p.year
    from lists as l
    cross join partners as p
    where coalesce(l.countries, '') = '' or list_contains(string_split(l.countries, ' '), p.partner)
),

traded_codes as (
    select distinct hs6 from {{ ref('stg_code_trade') }}
),

subheadings as (
    select t.code as sub8, substr(t.code, 1, 6) as hs6
    from {{ ref('stg_tariff_lines') }} as t
    join traded_codes as c on c.hs6 = substr(t.code, 1, 6)
    where t.digits = 8
),

-- Every prefix a list entry of 4, 6 or 8 digits could have, written out so that the join is on equality.
sub_prefixes as (
    select sub8, substr(sub8, 1, 4) as prefix from subheadings
    union all select sub8, substr(sub8, 1, 6) from subheadings
    union all select sub8, sub8 from subheadings
),

named_whole as (
    select distinct c.heading, p.sub8
    from sub_prefixes as p
    join {{ ref('stg_list_codes') }} as c on c.hts_prefix = p.prefix
),

statistical as (
    select s.sub8, t.code as stat10
    from subheadings as s
    join {{ ref('stg_tariff_lines') }} as t on t.digits = 10 and substr(t.code, 1, 8) = s.sub8
),

named_in_part as (
    select c.heading, s.sub8, count(*) as lines_named
    from statistical as s
    join {{ ref('stg_list_codes') }} as c on c.digits = 10 and c.hts_prefix = s.stat10
    group by c.heading, s.sub8
),

line_counts as (
    select sub8, count(*) as lines from statistical group by sub8
),

sub_shares as (
    select
        l.heading,
        s.hs6,
        s.sub8,
        case
            when w.sub8 is not null then 1.0
            when p.sub8 is not null then p.lines_named / n.lines
            else 0.0
        end as share
    from subheadings as s
    cross join lists as l
    left join named_whole as w on w.heading = l.heading and w.sub8 = s.sub8
    left join named_in_part as p on p.heading = l.heading and p.sub8 = s.sub8
    left join line_counts as n on n.sub8 = s.sub8
),

code_shares as (
    select heading, hs6, sum(share order by sub8) / count(*) as share from sub_shares group by heading, hs6
    union all
    select l.heading, c.hs6,
           case when exists (select 1 from {{ ref('stg_list_codes') }} as e
                             where e.heading = l.heading and e.digits <= 6
                               and e.hts_prefix = substr(c.hs6, 1, e.digits)) then 1.0 else 0.0 end
    from traded_codes as c
    cross join lists as l
    where c.hs6 not in (select hs6 from subheadings)
),

as_of as (
    select cast(greatest(cast(lists.retrieved as date), cast(comtrade.retrieved as date)) as date) as as_of
    from {{ source('stored', 'manifest') }}
),

grouped as (
    select
        r.heading, r.list_key, r.note, r.subdivision, r.what, r.program_id, r.program_name, r.status,
        r.rate_kind, r.points, r.partner, r.year, g.product_group, g.first_chapter,
        sum(t.value_usd order by t.hs6) as imports_usd,
        sum(t.value_usd * coalesce(s.share, 0) order by t.hs6) as covered_usd,
        count(distinct case when s.share > 0 then t.hs6 end) as codes_named
    from reach as r
    join {{ ref('stg_code_trade') }} as t on t.partner = r.partner and t.year = r.year
    join {{ ref('wits_groups') }} as g on substr(t.hs6, 1, 2) between g.first_chapter and g.last_chapter
    left join code_shares as s on s.heading = r.heading and s.hs6 = t.hs6
    group by all
)

select
    a.as_of,
    heading, list_key, note, subdivision, what, program_id, program_name, status, rate_kind, points,
    partner, year, product_group,
    round(imports_usd, 2) as imports_usd,
    round(covered_usd, 2) as covered_usd,
    round(case when imports_usd > 0 then covered_usd / imports_usd end, 9) as covered_share,
    codes_named
from grouped
cross join as_of as a
where imports_usd > 0
order by heading, partner, first_chapter
