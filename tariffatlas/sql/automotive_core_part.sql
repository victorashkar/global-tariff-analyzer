-- The row of Table A.1 a part's code falls in, by the first six digits of :code (an 8- or 10-digit US line is under
-- its subheading); none when the part is not a core part.
SELECT position, subheading, printed, ex, description, table_row
FROM automotive_core_part
WHERE subheading = substr(:code, 1, 6);
