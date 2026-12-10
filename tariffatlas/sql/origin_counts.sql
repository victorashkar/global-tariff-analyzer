SELECT
    (SELECT count(*) FROM origin_rule),
    (SELECT count(*) FROM origin_alternative),
    (SELECT count(*) FROM origin_alternative WHERE parsed = 1),
    (SELECT count(*) FROM origin_rule WHERE rvc_role = 'none'),
    (SELECT count(*) FROM origin_rule WHERE rvc_role = 'alternative'),
    (SELECT count(*) FROM origin_rule WHERE rvc_role = 'addition');
