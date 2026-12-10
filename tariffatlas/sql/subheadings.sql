-- The 8-digit subheadings of chapters 1 to 97, the level at which the lists name goods.
SELECT DISTINCT substr(code, 1, 8) AS sub8 FROM tariff_line WHERE length(code) >= 8 ORDER BY sub8;
