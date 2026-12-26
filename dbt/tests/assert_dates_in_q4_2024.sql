-- Gagal jika ada tanggal di luar Q4 2024
{% set checks = [('meta_ads','ad_date'), ('google_ads','ad_date'), ('sales','ordered_at'),
                 ('inventory','inventory_date'), ('ga4','event_date')] %}
{% for name, col in checks %}
select '{{ name }}' as model, count(*) as bad_rows
from {{ ref('stg_' ~ name) }}
where {{ col }} < date '2024-10-01' or {{ col }} >= date '2025-01-01'
having count(*) > 0
{% if not loop.last %}union all{% endif %}
{% endfor %}
