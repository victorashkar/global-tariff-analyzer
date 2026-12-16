-- The tariff-rate quotas of the product lists, from their note (data/hts/quotas.csv, written by scripts/refresh.py
-- notes from the chapter 99 PDF): note 33(i) sets 9903.94.31 for "certain passenger vehicles that are products of the
-- United Kingdom" under twelve subheadings of 8703, at 7.5 points on top of column 1, limited to 65,205 vehicles in
-- 2025 and to 100,000 a year "Beginning on January 1, 2026, and annually thereafter"; "Articles entered in excess of
-- this quantity are subject to all applicable tariffs", that is the list heading's own rate (9903.94.01, 25 points).
-- list_heading is the heading of the list the quota belongs to (33b: 9903.94.01). quota_from is the day the quota
-- heading's own words start it ("Effective with respect to entries on or after June 30, 2025"); null where they name
-- none. One row per quota heading.
select
    q.heading as quota_heading,
    l.heading as list_heading,
    q.list_key,
    q.note,
    q.subdivision,
    q.partner,
    q.unit,
    q.subheadings,
    cast(q.first_year as integer) as first_year,
    cast(q.first_year_limit as integer) as first_year_limit,
    cast(q.annual_from as date) as annual_from,
    cast(q.annual_limit as integer) as annual_limit,
    cast(q.quarter_limit as integer) as quarter_limit,
    q.quote,
    case when h.starts_on <> '' then {{ date_in_words('h.starts_on') }} end as quota_from
from {{ source('stored', 'quotas') }} as q
join {{ ref('stg_lists') }} as l on l.list_key = q.list_key
left join (
    select htsno, {{ regex_group('description',
                                 '^Effective with respect to entries,? on or after ([A-Z][a-z]+ [0-9]{1,2}, [0-9]{4})', 1) }}
               as starts_on
    from {{ ref('stg_headings') }}
) as h on h.htsno = q.heading
