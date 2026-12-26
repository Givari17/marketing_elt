select
    {{ clean_text('email_id') }}        as email_id,
    {{ clean_text('title') }}           as title,
    {{ clean_text('subject') }}         as subject,
    {{ clean_text('category') }}        as category,
    {{ clean_text('product') }}         as product,
    {{ clean_text('target_audience') }} as target_audience,
    {{ clean_text('day_of_week') }}     as day_of_week,
    {{ clean_text('times_of_day') }}    as time_of_day,
    {{ to_int('subject_len') }}         as subject_len,
    {{ to_int('body_len') }}            as body_len,
    {{ to_int('no_of_cta') }}           as cta_count,
    {% for c in ['is_weekend','is_image','is_personalised','is_quote','is_timer',
                 'is_emoticons','is_discount','is_price','is_urgency'] -%}
    {{ to_int(c) }} as {{ c }},
    {% endfor -%}
    {{ to_num('ctr_hypothetical') }}    as ctr_hypothetical,
    _period, _source_file, _loaded_at, _row_hash
from {{ source('raw', 'email_marketing') }}
where {{ clean_text('email_id') }} is not null  -- buang baris kosong
