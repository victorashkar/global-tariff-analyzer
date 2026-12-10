-- A group with unbound lines, or whose averages are not comparable, must not show an overhang; a fully bound
-- group must show one. Rows returned fail the test.
select reporter, product_group, binding, overhang
from {{ ref('binding_overhang') }}
where (binding <> 'fully bound' and overhang is not null)
   or (binding = 'fully bound' and overhang is null)
