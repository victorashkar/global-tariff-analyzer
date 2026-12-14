-- Dimension of the product lists, for the Tableau extract and the Power BI model: one row per product-list
-- heading and heading whose rate a partner pays on it (rate_key = heading/rate_heading).
--
-- Each list has its general row, whose rate is the list heading's own (rate_heading = heading, the partners it
-- reaches in countries), and one row per heading that sets the list's duty for one partner
-- (stg_partner_list_rates: 9903.94.43 for Japan's car parts, 9903.76.22 for the EU's furniture), with that
-- heading's rate, kind and countries and its own text (rate_description). Each row carries the note and subdivision
-- that print the list's codes, its status (the list heading's), how many codes the list names, the note's
-- sentence that narrows it (condition, blank when the note has none), the headings whose duties its goods are not
-- subject to, and whether a scenario takes it only when the user states its note's condition (needs_statement,
-- with the sentence to state). A list given by such a condition carries its paired heading (int_condition_pairs: the
-- heading its goods fall to when they do not meet it, 9903.08.21 9903.08.22 for the certified drones) and the words
-- of the note or heading the pair rests on; a list with a partner's tariff-rate quota carries the quota heading
-- (stg_list_quotas: 9903.94.31, the UK's cars, on 9903.94.01). A slicer on heading still picks one list: it selects
-- the general row and the partners' rows together.
with codes as (
    select heading, count(*) as codes from {{ ref('stg_list_codes') }} group by heading
),

rates as (
    select
        l.heading, l.heading as rate_heading, h.rate_kind, h.points, coalesce(h.countries, '') as countries,
        false as partner_rate, '' as rate_description
    from {{ ref('stg_lists') }} as l
    join {{ ref('stg_headings') }} as h on h.htsno = l.heading
    union all
    select distinct
        heading, rate_heading, rate_kind, points, countries, true, rate_description
    from {{ ref('stg_partner_list_rates') }}
)

select
    r.heading || '/' || r.rate_heading as rate_key,
    l.heading,
    l.list_key,
    l.note,
    l.subdivision,
    l.what,
    case when h.program_id like 's301%' then 'Section 301' else 'Section 232' end as legal_basis,
    h.program_id,
    h.program_name,
    h.status,
    r.rate_kind,
    r.points,
    r.countries,
    c.codes,
    l.condition <> '' as has_condition,
    l.condition,
    l.not_subject_to,
    l.needs_statement,
    l.statement,
    r.rate_heading,
    r.partner_rate,
    r.rate_description,
    coalesce(p.paired_headings, '') as paired_headings,
    coalesce(p.quote, '') as paired_quote,
    coalesce(q.quota_heading, '') as quota_heading
from {{ ref('stg_lists') }} as l
join {{ ref('stg_headings') }} as h on h.htsno = l.heading
join codes as c on c.heading = l.heading
join rates as r on r.heading = l.heading
left join {{ ref('int_condition_pairs') }} as p on p.heading = l.heading
left join {{ ref('stg_list_quotas') }} as q on q.list_heading = l.heading
order by l.heading, r.rate_heading
