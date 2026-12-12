-- How much of the deposit-rate tables is filled: cases, notices, company rows, cases with an all-others rate, and
-- companies named in the appendices of companies not selected for individual examination.
SELECT (SELECT COUNT(DISTINCT case_number) FROM deposit_notice),
       (SELECT COUNT(*) FROM deposit_notice),
       (SELECT COUNT(*) FROM deposit_rate),
       (SELECT COUNT(DISTINCT case_number) FROM deposit_notice WHERE all_others_rate IS NOT NULL),
       (SELECT COUNT(*) FROM (SELECT DISTINCT case_number, document_number, position FROM deposit_appendix_company));
