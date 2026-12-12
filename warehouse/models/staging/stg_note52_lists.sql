-- The unconditional lists of US note 52 to chapter 99 (data/hts/note52_lists.csv): the entries whose code alone
-- lifts a country-wide duty of headings 9903.05.20 to 9903.05.84, with no condition to meet (condition_text ''),
-- such as subdivision (b), which lifts every one of those headings from the goods it lists. Left out: the lists
-- with a condition (named articles inside a subheading, civil aircraft, pharmaceutical use) and the conditions
-- on every code of an origin (Canada's and Mexico's goods entered free under USMCA, subdivisions (g) and (h)),
-- which no code can settle. One row per exception heading and code; lifts holds the headings whose duty the
-- entry removes, separated by spaces.
select distinct
    subdivision,
    heading,
    lifts,
    hts_prefix,
    entry,
    length(hts_prefix) as digits
from {{ source('stored', 'note52_lists') }}
where coalesce(condition_text, '') = '' and coalesce(hts_prefix, '') <> ''
