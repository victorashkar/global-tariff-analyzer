-- Each 10-digit line of stg_census_hts10, marked on the passenger-vehicle list, on the wood-product list or on
-- neither. The lists are the code lists of the section 232 headings whose goods the country-wide headings leave
-- out (heading 9903.05.90, US note 52(f): "passenger vehicles ... and light trucks; ... wood products"):
--
--   vehicles  9903.94.01  US note 33(b), passenger vehicles and light trucks (8 digits, chapter 87)
--   wood      9903.76.01  note 37(b), softwood timber and lumber (chapter 44)
--             9903.76.02  note 37(d), upholstered wooden furniture (10 digits, chapter 94)
--             9903.76.03  note 37(f), kitchen cabinets and vanities and their parts (10 digits, chapter 94)
--
-- A line is on a list when one of the list's entries is a prefix of its number, while the heading is in force
-- (stg_headings). A 6-digit code cannot say this: 8703.23 holds the passenger cars of 8703.23.01 and nothing
-- else, but 8704.21 holds light trucks and heavier ones, 9401.61 upholstered wooden seats among others. The car
-- parts of note 33(g) are not here: they are charged as a list of their own, and their codes lie in chapters the
-- Census file does not hold. The rule is the macro mark_vehicles_wood (macros/vehicles_wood.sql), which
-- int_usmca_hts10_lines applies to the monthly USMCA claims by line as well.
with lines as (
    select partner, year, hts10, hs6, chapter, value_usd from {{ ref('stg_census_hts10') }}
),

marked as (
    {{ mark_vehicles_wood('lines', ['partner', 'year', 'hts10']) }}
)

select partner, year, hts10, hs6, chapter, value_usd, vehicles_heading, wood_heading, on_vehicles, on_wood
from marked
