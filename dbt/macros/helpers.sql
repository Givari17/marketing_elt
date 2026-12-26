{% macro generate_schema_name(custom_schema_name, node) -%}
    {{ custom_schema_name | trim if custom_schema_name else target.schema }}
{%- endmacro %}

{% macro clean_text(col) -%}
    nullif(trim({{ col }}), '')
{%- endmacro %}

{# Angka bulat di raw bisa tertulis "130.0" #}
{% macro to_int(col) -%}
    cast(try_cast({{ clean_text(col) }} as double) as bigint)
{%- endmacro %}

{% macro to_num(col) -%}
    try_cast({{ clean_text(col) }} as double)
{%- endmacro %}

{# Menerima yyyy-mm-dd dan dd/mm/yyyy #}
{% macro to_date(col) -%}
    cast(coalesce(try_strptime({{ clean_text(col) }}, '%Y-%m-%d'),
                  try_strptime({{ clean_text(col) }}, '%d/%m/%Y')) as date)
{%- endmacro %}
