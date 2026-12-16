SELECT position, alternative_text, shift, within, rvc_transaction_value, rvc_net_cost, condition_text, applies_to, parsed,
       rvc_build_up, rvc_build_down
FROM origin_alternative
WHERE rule_id = :rule_id
ORDER BY position;
