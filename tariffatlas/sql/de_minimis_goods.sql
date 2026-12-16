-- The subparagraphs of one agreement's exceptions to de minimis that name goods of this code, whatever the material.
SELECT DISTINCT letter
FROM de_minimis_exception
WHERE agreement = :agreement
  AND substr(:good, 1, length(good_low)) BETWEEN good_low AND good_high
ORDER BY letter;
