{#
  D16 data-quality cases on a reconciliation model (int_trade_*_hs4_recon). Returns one row per case, so the test
  count is the number of cases. Attach with severity: warn.
    hs6_without_hs4        HS6 lines exist but the HS4 row does not
    hs6_exceeds_hs4        the HS6 sum is above the HS4 value by more than 1 USD (no negative remainder is emitted)
    hs4_weight_above_hs6   HS4 weight is above the HS6 weight by more than 0.5%
#}
{% test hs4_hs6_issue(model, kind) %}
select * from {{ model }}
where
{% if kind == 'hs6_without_hs4' %}
    has_hs6 and not has_hs4
{% elif kind == 'hs6_exceeds_hs4' %}
    has_hs4 and has_hs6 and hs6_value - hs4_value > 1
{% elif kind == 'hs4_weight_above_hs6' %}
    has_hs4 and coalesce(hs4_weight, 0) > 0 and coalesce(hs4_weight, 0) > coalesce(hs6_weight, 0) * 1.005
{% else %}
    {{ exceptions.raise_compiler_error("unknown kind " ~ kind) }}
{% endif %}
{% endtest %}
