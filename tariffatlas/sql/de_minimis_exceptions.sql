-- The subparagraphs of Annex 4-A that keep de minimis from saving this material in this good.
SELECT DISTINCT letter, quote
FROM de_minimis_exception
WHERE substr(:material, 1, length(material_low)) BETWEEN material_low AND material_high
  AND substr(:good, 1, length(good_low)) BETWEEN good_low AND good_high
  AND (same_subheading = 0 OR substr(:material, 1, 6) = substr(:good, 1, 6))
ORDER BY letter;
