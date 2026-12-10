-- How much of the deposit-rate tables is filled: cases, notices, company rows, and cases with an all-others rate.
SELECT (SELECT COUNT(DISTINCT case_number) FROM deposit_notice),
       (SELECT COUNT(*) FROM deposit_notice),
       (SELECT COUNT(*) FROM deposit_rate),
       (SELECT COUNT(DISTINCT case_number) FROM deposit_notice WHERE all_others_rate IS NOT NULL);
