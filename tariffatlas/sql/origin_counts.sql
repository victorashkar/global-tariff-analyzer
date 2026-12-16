SELECT
    (SELECT count(*) FROM origin_rule WHERE agreement = :agreement),
    (SELECT count(*) FROM origin_alternative a JOIN origin_rule r USING (rule_id) WHERE r.agreement = :agreement),
    (SELECT count(*) FROM origin_alternative a JOIN origin_rule r USING (rule_id)
     WHERE r.agreement = :agreement AND a.parsed = 1),
    (SELECT count(*) FROM origin_rule WHERE agreement = :agreement AND rvc_role = 'none'),
    (SELECT count(*) FROM origin_rule WHERE agreement = :agreement AND rvc_role = 'alternative'),
    (SELECT count(*) FROM origin_rule WHERE agreement = :agreement AND rvc_role = 'addition');
