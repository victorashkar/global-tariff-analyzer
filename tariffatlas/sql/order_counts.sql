-- How many orders and listed HTS numbers are loaded.
SELECT (SELECT count(*) FROM adcvd_order), (SELECT count(*) FROM adcvd_code);
