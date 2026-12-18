-- Seventh fact of the Tableau extract: per partner, WTO notice against US goods and product group, the US exports
-- the notice's list reaches and the points of duty it would add, from the mart partner_measures_on_us of this build.
-- It joins tableau_countries, tableau_product_groups and the notice dimension tableau_wto_notices (on symbol).
-- It carries both sides' listed dollars with their basis: listed_usd on the partner's CN lines (basis 'CN lines,
-- partner side', Eurostat), listed_usd_us on Schedule B's lines (basis_us 'Schedule B lines, US side', Census), and
-- listed_usd_upper, the 6-digit match; either basis is '6-digit upper bound' where its side has no lines.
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
    listed_rate,
    basis,
    listed_usd_us,
    basis_us,
    listed_usd_upper,
    undecided_usd_us
from {{ ref('partner_measures_on_us') }}
