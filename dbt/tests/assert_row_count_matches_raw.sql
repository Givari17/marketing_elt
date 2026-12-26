-- Gagal jika staging kehilangan/menambah baris selain yang sengaja difilter
{% set checks = [
    ('meta_ads', 'true'),
    ('google_ads', 'true'),
    ('sales', 'true'),
    ('inventory', 'true'),
    ('ga4', 'true'),
    ('email_marketing', "nullif(trim(email_id), '') is not null")
] %}
{% for name, cond in checks %}
select '{{ name }}' as model
where (select count(*) from {{ source('raw', name) }} where {{ cond }})
   <> (select count(*) from {{ ref('stg_' ~ name) }})
{% if not loop.last %}union all{% endif %}
{% endfor %}
