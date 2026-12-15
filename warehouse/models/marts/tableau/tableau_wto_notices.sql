-- Dimension of the Tableau extract and the Power BI model: one row per WTO notice of proposed suspension of
-- concessions against US goods, keyed on its symbol, with the notifying member, the date circulated, the status and
-- the sentence of the notice that states it, the rate its form sentence names (null when none), that sentence, the
-- number of product lines and the address of the document. Notices without a product list are kept, so a slicer
-- shows every notice, the ones that reach no listed goods included.
select
    symbol,
    member,
    circulated,
    status,
    status_quote,
    rate as notice_rate,
    form_quote,
    product_lines,
    product_lines > 0 as lists_products,
    url
from {{ ref('stg_wto_notices') }}
