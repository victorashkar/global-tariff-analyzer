-- Dimension of the product lists, for the Tableau extract and the Power BI model: one row per product-list
-- heading (stg_lists), with the note and subdivision that print its codes, the heading's rate and status
-- (stg_headings), how many codes the list names, the note's sentence that narrows it (condition, blank when
-- the note has none), the headings whose duties its goods are not subject to, and whether a scenario takes it only
-- when the user states its note's condition (needs_statement, with the sentence to state). The key is heading.
with codes as (
    select heading, count(*) as codes from {{ ref('stg_list_codes') }} group by heading
)

select
    l.heading,
    l.list_key,
    l.note,
    l.subdivision,
    l.what,
    case when h.program_id like 's301%' then 'Section 301' else 'Section 232' end as legal_basis,
    h.program_id,
    h.program_name,
    h.status,
    h.rate_kind,
    h.points,
    coalesce(h.countries, '') as countries,
    c.codes,
    l.condition <> '' as has_condition,
    l.condition,
    l.not_subject_to,
    l.needs_statement,
    l.statement
from {{ ref('stg_lists') }} as l
join {{ ref('stg_headings') }} as h on h.htsno = l.heading
join codes as c on c.heading = l.heading
order by l.heading
