-- The agreement rates a line prints for one origin, through the agreement's list of partners.
SELECT s.program, s.rate, p.name
FROM special_program AS s
JOIN program AS p ON p.program = s.program
JOIN program_country AS c ON c.program = s.program
WHERE s.code = :code
  AND c.iso3 = :iso3
ORDER BY s.program;
