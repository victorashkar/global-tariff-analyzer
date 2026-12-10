-- Each company's cash deposit rate under one order: the rate of the most recently completed segment that
-- names it (19 CFR 351.212; the cash deposit section of every review notice says so). "Most recent" goes by
-- the end of the period the segment covers, then by publication, so that a court-ordered amendment of an
-- old review, published later, does not displace the rate of a newer review.
WITH ranked AS (
    SELECT r.exporter, r.producer, r.company_key, r.rate, r.unit, r.kind, n.segment, n.period_start,
           n.period_end, n.document_number, n.document_title, n.document_date, n.url,
           ROW_NUMBER() OVER (
               PARTITION BY r.company_key
               ORDER BY COALESCE(NULLIF(n.period_end, ''), n.document_date) DESC, n.document_date DESC,
                        n.document_number DESC) AS newest,
           COUNT(*) OVER (PARTITION BY r.company_key) AS notices
    FROM deposit_rate AS r
    JOIN deposit_notice AS n ON n.case_number = r.case_number AND n.document_number = r.document_number
    WHERE r.case_number = :case_number
)
SELECT exporter, producer, company_key, rate, unit, kind, segment, period_start, period_end, document_number,
       document_title, document_date, url, notices
FROM ranked
WHERE newest = 1
ORDER BY kind, exporter, producer;
