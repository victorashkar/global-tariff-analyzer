-- Seventh fact of the Tableau extract: per partner, WTO notice against US goods and product group, the US exports
-- the notice's list reaches and the points of duty it would add, from the mart partner_measures_on_us of this build.
-- It joins tableau_countries, tableau_product_groups and the notice dimension tableau_wto_notices (on symbol).
select
    partner as partner_iso3,
    symbol,
    product_group,
    year,
    exports_usd,
    listed_usd,
    covered_share,
    codes_listed,
    extra_duty_usd,
    extra_points,
    listed_rate
from {{ ref('partner_measures_on_us') }}
