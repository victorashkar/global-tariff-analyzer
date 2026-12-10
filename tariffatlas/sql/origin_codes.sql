SELECT position, role, low, high
FROM origin_code
WHERE rule_id = :rule_id
ORDER BY position, role, low;
