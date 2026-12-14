-- Every list given by a condition no code can show (stg_lists.needs_statement) has exactly one pair in
-- int_condition_pairs, every pair of a heading in the stored schedule belongs to such a list (a pair of a heading the
-- stored schedule does not hold, as in a test build of one list, has nothing to apply to), and every paired heading it names is a heading of the
-- stored schedule. (Not one of the same status: 9903.91.15 opens on January 10, 2027 like the crane heading it
-- pairs with, but its text starts "Notwithstanding heading 9903.91.14, effective ...", which stg_headings does not
-- read as an opening date.) Rows returned fail.
with conditional as (
    select heading from {{ ref('stg_lists') }} where needs_statement
),

counted as (
    select c.heading, count(p.heading) as pairs
    from conditional as c
    left join {{ ref('int_condition_pairs') }} as p on p.heading = c.heading
    group by c.heading
),

named as (
    select p.heading, count(h.htsno) as found,
           length(p.paired_headings) - length(replace(p.paired_headings, ' ', '')) + 1 as written
    from {{ ref('int_condition_pairs') }} as p
    left join {{ ref('stg_headings') }} as h on {{ has_word('p.paired_headings', 'h.htsno') }}
    group by p.heading, p.paired_headings
)

select heading, 'not one pair' as failure from counted where pairs <> 1
union all
select heading, 'a pair of a list given by no condition' from {{ ref('condition_pairs') }}
where heading not in (select heading from conditional)
  and heading in (select htsno from {{ ref('stg_headings') }})
union all
select heading, 'a paired heading not in the stored schedule' from named where found <> written
