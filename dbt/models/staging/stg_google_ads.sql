with src as (
    select
        *,
        lower({{ clean_text('location') }}) as location_key,
        coalesce({{ clean_text('campaign_name') }}, {{ clean_text('campaign') }}) as campaign_raw
    from {{ source('raw', 'google_ads') }}
)

select
    {{ to_date('ad_date') }}       as ad_date,
    {{ clean_text('ad_id') }}      as ad_id,
    case when campaign_raw = 'Web Traffict' then 'Web Traffic' else campaign_raw end as campaign_name,
    case when location_key in ('{{ var("india_locations") | join("', '") }}') then null
         else location_key end         as location,
    lower({{ clean_text('device') }}) as device,
    {{ to_int('clicks') }}         as clicks,
    {{ to_int('impressions') }}    as impressions,
    {{ to_num('cost') }}           as cost,
    {{ to_int('leads') }}          as leads,
    {{ to_int('conversions') }}    as conversions,
    {{ to_num('sale_amount') }}    as sale_amount,
    _period, _source_file, _loaded_at, _row_hash
from src
