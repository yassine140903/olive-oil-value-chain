{#
  The year column stays inside the fact's window (vars <window>_year_start / <window>_year_end in dbt_project.yml,
  window = 'world' or 'bilateral'), so the tests cannot drift from the fact models. Returns the offending rows.
#}
{% test year_in_window(model, column_name, window) %}
select {{ column_name }} from {{ model }}
where {{ column_name }} is null
   or {{ column_name }} not between {{ var(window ~ '_year_start') }} and {{ var(window ~ '_year_end') }}
{% endtest %}
