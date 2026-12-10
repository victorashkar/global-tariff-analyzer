-- List entries that take one code out of one heading's reach. A listed code covers every line that
-- starts with it, so an 8-digit entry covers its 10-digit lines and an empty prefix covers every code.
-- Entries the code alone decides come first, then the longest (most precise) entry.
SELECT e.note, e.subdivision, e.heading, e.hts_prefix, e.entry, e.condition_text, e.source_quote
FROM exemption AS e
JOIN exemption_lifts AS l ON l.heading = e.heading
WHERE l.lifts = :heading
  AND :code LIKE e.hts_prefix || '%'
ORDER BY e.condition_text <> '', length(e.hts_prefix) DESC, e.heading;
