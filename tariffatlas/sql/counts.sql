-- Size of the loaded book, for the sources page and the tests.
SELECT
    (SELECT count(*) FROM tariff_line)                                  AS lines,
    (SELECT count(*) FROM tariff_line WHERE length(code) = 10)          AS statistical_lines,
    (SELECT count(*) FROM tariff_line WHERE general <> '')              AS rate_lines,
    (SELECT count(*) FROM special_program)                              AS special_rates;
