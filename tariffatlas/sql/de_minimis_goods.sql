-- The subparagraphs of Annex 4-A that name goods of this code, whatever the material.
SELECT DISTINCT letter
FROM de_minimis_exception
WHERE substr(:good, 1, length(good_low)) BETWEEN good_low AND good_high
ORDER BY letter;
