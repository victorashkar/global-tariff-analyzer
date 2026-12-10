-- The list entries of one exception heading, those that hold the code first (longest entry first).
-- A heading claimed for goods whose code is not on its list still returns its entries, for the quote.
SELECT note, subdivision, heading, hts_prefix, entry, condition_text, source_quote
FROM exemption
WHERE heading = :heading
ORDER BY :code LIKE hts_prefix || '%' DESC, length(hts_prefix) DESC
LIMIT 1;
