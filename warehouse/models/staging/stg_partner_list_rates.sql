-- The headings that set a product list's duty for one partner, one row per list heading and partner.
--
-- A list's introducing sentence names the headings whose rates apply to its goods (stg_lists.quote). Note 33(g)
-- says "the rates of duty set forth in heading 9903.94.05, 9903.94.42, 9903.94.43, 9903.94.52, 9903.94.53,
-- 9903.94.62, 9903.94.63, 9903.94.66 and 9903.94.67 applies to parts of passenger vehicles"; 9903.94.05 charges
-- every partner 25 points on top of the column 1 rate, and the others name one partner each in the schedule's
-- own text (stg_headings.countries): 9903.94.43 charges parts of Japan "15%" in all where column 1 is under 15
-- percent, 9903.94.42 nothing more where it is 15 or over. So a heading the quote names becomes a partner's own
-- rate on the list when it:
--
--   is named in the sentence "the rates of duty set forth in heading(s) ..." (notes 33(b) and (g), 37(d) and (f));
--   a heading a note names in another sentence (note 16(c) names 9903.82.04, the UK's steel and aluminum, only to
--   say where a weight condition applies) is not taken;
--   is not the list's heading nor another list's (9903.08.23 and 9903.08.24 share one sentence of note 43(d) and
--   are lists of their own), names countries (not '*', general note 3(b)), and is in force;
--   charges a rate ('additive' or 'total'). Its twin of rate 'none' (column 1 at or above the 15) is left out:
--   a 'total' of 15 already adds max(0, 15 - column 1), which is 0 there, so the pair is one rate;
--   is not one of "certain entries under" it (note 33(b) on 9903.94.31: the United Kingdom's cars pay 7.5 within a
--   yearly quota whose size the stored text does not give, so they stay at the list's 25).
--
-- A heading that names "EU" reaches each member nation (macro reaches); the partners are those with trade by code.
-- The test unique_together holds one rate per list and partner.
with partners as (
    select distinct partner from {{ ref('stg_code_trade') }}
),

-- The headings of the sentence "the rates of duty set forth in heading(s) ..." up to the verb: a list of numbers
-- joined by commas and "and", which stops before "and certain entries under 9903.94.31".
rate_sentences as (
    select
        heading, list_key, quote,
        {{ regex_group('quote', 'set forth in headings? ([0-9][0-9., ]*((and|or) [0-9][0-9., ]*)*)', 1) }} as rate_headings
    from {{ ref('stg_lists') }}
),

named as (
    select
        l.heading, l.list_key, h.htsno as rate_heading, h.rate_kind, h.points, h.rate_text, h.countries,
        h.description as rate_description, h.status, h.program_id
    from rate_sentences as l
    join {{ ref('stg_headings') }} as h
        on l.rate_headings like '%' || h.htsno || '%'
       and h.htsno <> l.heading
    where coalesce(h.countries, '') not in ('', '*')
      and h.htsno not in (select heading from {{ ref('stg_lists') }})
      and h.rate_kind in ('additive', 'total')
      and h.status = 'in force'
      and l.quote not like '%certain entries under ' || h.htsno || '%'
)

select
    n.heading, n.list_key, p.partner, n.rate_heading, n.rate_kind, n.points, n.rate_text, n.countries,
    n.rate_description, n.status, n.program_id
from named as n
join partners as p on {{ reaches('n.countries', 'p.partner') }}
