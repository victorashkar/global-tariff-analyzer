-- The rate for producers and exporters with no rate of their own under one order: the one stated by the
-- most recent notice that states it (the all-others rate of the investigation, or in a non-market economy
-- the country-wide entity's rate, which a review of that entity can change).
SELECT all_others_rate, all_others_unit, all_others_basis, segment, period_start, period_end, document_number,
       document_title, document_date, url, all_others_quote, all_others_paragraph
FROM deposit_notice
WHERE case_number = :case_number AND all_others_rate IS NOT NULL
ORDER BY COALESCE(NULLIF(period_end, ''), document_date) DESC, document_date DESC, document_number DESC
LIMIT 1;
