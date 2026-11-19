{# Grain test: every combination of the given columns appears once. (dbt_utils is not used: no package download.) #}
{% test unique_combination(model, columns) %}
select {{ columns | join(', ') }}, count(*) as copies
from {{ model }}
group by {{ columns | join(', ') }}
having count(*) > 1
{% endtest %}
