-- What a good on two live product lists pays, one row per pair of live list headings (A before B in number). The
-- rule of a pair does not depend on the partner or the product group, so it is settled once here and read by
-- list_pair_overlap (two lists) and list_triple_overlap (three lists, each of whose three pairs is a row here).
--
-- First, a rule a proclamation sets beyond the schedule's text (the seed stacking_rules, each with the Federal
-- Register sentence it rests on): where the seed has the pair, its on_both holds, whatever the headings' text and
-- notes would give. Otherwise the headings' own text and the notes:
--
--   B names A among its exceptions, or A's note says its goods are not subject to B     on_both = 'A only'
--   A names B among its exceptions, or B's note says its goods are not subject to A     on_both = 'B only'
--   the note says the two headings are mutually exclusive (note 43(a))                  on_both = 'one of the two'
--   neither, and both headings additive                                                 on_both = 'both add'
--   both directions, or a heading that is not additive                                  on_both = 'not settled'
--
-- (list_pair_overlap explains each case with the headings it was written for.) A list a user has to state a
-- condition for (stg_lists.statement) is paired only where the seed settles the pair.
with live as (
    select
        l.heading, l.what, l.not_subject_to, l.exclusive_with, l.needs_statement,
        h.rate_kind, h.points, h.countries, h.program_id,
        {{ regex_group('h.description',
                       '^Except[a-z ]* headings? ([0-9][0-9., ]*((and|or) [0-9][0-9., ]*)*)', 1) }} as excepted
    from {{ ref('stg_lists') }} as l
    join {{ ref('stg_headings') }} as h on h.htsno = l.heading
    where h.status = 'in force'
),

pairs as (
    select
        a.heading as heading_a, b.heading as heading_b,
        a.what as what_a, b.what as what_b,
        a.program_id as program_a, b.program_id as program_b,
        a.rate_kind as rate_kind_a, b.rate_kind as rate_kind_b,
        a.points as points_a, b.points as points_b,
        a.countries as countries_a, b.countries as countries_b,
        coalesce(a.excepted like '%' || b.heading || '%', false) as a_excepts_b,
        coalesce(b.excepted like '%' || a.heading || '%', false) as b_excepts_a,
        {{ has_word('a.not_subject_to', 'b.heading') }} as a_not_subject_to_b,
        {{ has_word('b.not_subject_to', 'a.heading') }} as b_not_subject_to_a,
        {{ has_word('a.exclusive_with', 'b.heading') }} or {{ has_word('b.exclusive_with', 'a.heading') }}
            as exclusive,
        r.on_both as rule_on_both,
        coalesce(r.document_number, '') as rule_document,
        r.citation || ', ' || r.clause || ': "' || r.quote || '"' as rule_basis
    from live as a
    join live as b on a.heading < b.heading
    left join {{ ref('stacking_rules') }} as r on r.heading_a = a.heading and r.heading_b = b.heading
    where not (a.needs_statement or b.needs_statement) or r.on_both is not null
),

ruled as (
    select
        *,
        case
            when rule_on_both is not null then rule_on_both
            when (b_excepts_a or a_not_subject_to_b) and (a_excepts_b or b_not_subject_to_a) then 'not settled'
            when exclusive then 'one of the two'
            when b_excepts_a or a_not_subject_to_b then 'A only'
            when a_excepts_b or b_not_subject_to_a then 'B only'
            when rate_kind_a = 'additive' and rate_kind_b = 'additive' then 'both add'
            else 'not settled'
        end as on_both
    from pairs
)

select
    *,
    case
        when rule_on_both is not null then 'a proclamation sets it: ' || rule_basis
        when on_both = 'one of the two'
            then 'the note says headings ' || heading_a || ' and ' || heading_b || ' are mutually exclusive: a good '
                 || 'pays one of the two, by a fact its code does not show'
        when on_both = 'both add' then 'neither heading''s text or note excepts the other; both add their points to the subheading''s duty'
        when on_both = 'A only' then case when b_excepts_a
                                then 'heading ' || heading_b || ' excepts heading ' || heading_a || ' in its own text'
                                else 'the note of heading ' || heading_a || ' says its goods are not subject to heading '
                                     || heading_b end
        when on_both = 'B only' then case when a_excepts_b
                                then 'heading ' || heading_a || ' excepts heading ' || heading_b || ' in its own text'
                                else 'the note of heading ' || heading_b || ' says its goods are not subject to heading '
                                     || heading_a end
        else 'the two headings'' texts do not settle it'
    end as on_both_basis
from ruled
