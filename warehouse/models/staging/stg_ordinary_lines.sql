-- Lines of chapters 1 to 97 that carry a rate. Statistical 10-digit lines print none and are left out.
select
    l.htsno,
    l.description,
    l.general,
    l.special,
    l.other as column_2,
    r.refreshed_on
from {{ source('stored', 'chapters') }} as l
cross join (select refreshed_on from {{ ref('stg_refreshes') }} where dataset = 'ordinary_lines') as r
where l.htsno <> '' and (l.general <> '' or l.special <> '' or l.other <> '')
