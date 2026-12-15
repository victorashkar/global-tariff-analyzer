-- Each company's cash deposit rate under one order: the rate of the most recently completed segment that
-- names it (19 CFR 351.212; the cash deposit section of every review notice says so). "Most recent" goes by
-- the end of the period the segment covers, then by publication, so that a court-ordered amendment of an
-- old review, published later, does not displace the rate of a newer review.
-- A segment names a company in its rate table (kind 'company'), or in the appendix that lists the companies it
-- did not examine one by one (kind 'appendix'): those pay the notice's own rate for the companies not selected,
-- the deposit_rate row of kind 'non-selected' of the same case and notice. The non-selected rows themselves stay
-- in the list, under their label, so that the worksheet can tell when a later review covered companies by name.
-- quote and paragraph say where the rate is printed: the table row or sentence, or for a company of an appendix
-- the item as listed and the appendix heading.
WITH named AS (
    SELECT r.case_number, r.document_number, r.exporter, r.producer, r.company_key, r.rate, r.unit, r.kind,
           r.quote, r.paragraph
    FROM deposit_rate AS r
    WHERE r.case_number = :case_number
    UNION ALL
    SELECT a.case_number, a.document_number, a.company, a.producer, a.company_key, r.rate, r.unit, 'appendix',
           a.listed_as, a.heading
    FROM deposit_appendix_company AS a
    JOIN deposit_rate AS r
      ON r.case_number = a.case_number AND r.document_number = a.document_number AND r.kind = 'non-selected'
    WHERE a.case_number = :case_number
),
ranked AS (
    SELECT c.exporter, c.producer, c.company_key, c.rate, c.unit, c.kind, c.quote, c.paragraph, n.segment, n.period_start,
           n.period_end, n.document_number, n.document_title, n.document_date, n.url,
           ROW_NUMBER() OVER (
               PARTITION BY c.company_key
               ORDER BY COALESCE(NULLIF(n.period_end, ''), n.document_date) DESC, n.document_date DESC,
                        n.document_number DESC, CASE c.kind WHEN 'company' THEN 0 ELSE 1 END) AS newest,
           COUNT(*) OVER (PARTITION BY c.company_key) AS notices
    FROM named AS c
    JOIN deposit_notice AS n ON n.case_number = c.case_number AND n.document_number = c.document_number
)
SELECT exporter, producer, company_key, rate, unit, kind, segment, period_start, period_end, document_number,
       document_title, document_date, url, notices, quote, paragraph
FROM ranked
WHERE newest = 1
ORDER BY kind = 'non-selected', exporter, producer;
