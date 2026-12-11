-- Every 8-digit subheading and 10-digit statistical line of chapters 1 to 97, digits only. The lists name
-- codes down to 10 digits, the trade is known by 6: these lines are what a 6-digit code's trade is split over.
select distinct
    replace(htsno, '.', '') as code,
    length(replace(htsno, '.', '')) as digits
from {{ source('stored', 'chapters') }}
where length(replace(htsno, '.', '')) in (8, 10)
