with src as (
    select *, cast(try_strptime(event_date, '%Y%m%d') as date) as original_date
    from {{ source('raw', 'ga4') }}
)

select
    original_date + {{ var('ga4_day_shift') }}  as event_date,
    original_date,
    make_timestamp(try_cast(event_timestamp as bigint))
        + interval ({{ var('ga4_day_shift') }}) day as event_at,
    {{ clean_text('event_name') }}              as event_name,
    {{ clean_text('user_pseudo_id') }}          as user_pseudo_id,
    json_extract_string(device, '$.device.category') as device_category,
    json_extract_string(geo, '$.geo.country')        as country,
    json_extract_string(traffic_source, '$.traffic_source.source') as traffic_source,
    json_extract_string(traffic_source, '$.traffic_source.medium') as traffic_medium,
    event_params, ecommerce, items,  -- diurai di intermediate
    _period, _source_file, _loaded_at, _row_hash
from src
