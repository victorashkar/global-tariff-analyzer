-- Every program printed in a line's special column, with its rate and name.
SELECT s.program, s.rate, COALESCE(p.name, 'not described in the stored list') AS name
FROM special_program AS s
LEFT JOIN program AS p ON p.program = s.program
WHERE s.code = :code
ORDER BY s.program;
