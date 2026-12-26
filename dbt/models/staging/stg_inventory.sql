select
    -- hanya tahun 2023 yang digeser, aman jika sumber nanti diperbaiki
    cast(case when year({{ to_date('"date"') }}) = 2023
              then {{ to_date('"date"') }} + interval 1 year
              else {{ to_date('"date"') }} end as date) as inventory_date,
    {{ to_date('"date"') }}             as original_date,
    {{ clean_text('store_id') }}        as store_id,
    {{ clean_text('product_id') }}      as product_id,
    {{ clean_text('category') }}        as category,
    {{ clean_text('product_segment') }} as product_segment,
    {{ clean_text('region') }}          as region,
    {{ to_int('inventory_level') }}     as inventory_level,
    {{ to_int('units_sold') }}          as units_sold,
    {{ to_int('units_ordered') }}       as units_ordered,
    {{ to_num('demand_forecast') }}     as demand_forecast,
    {{ to_num('price') }}               as price,
    {{ to_num('discount') }}            as discount,
    {{ to_num('competitor_pricing') }}  as competitor_price,
    {{ clean_text('weather_condition') }} as weather_condition,
    {{ to_int('holiday_promotion') }}   as is_holiday_promo,
    {{ clean_text('seasonality') }}     as seasonality,
    _period, _source_file, _loaded_at, _row_hash
from {{ source('raw', 'inventory') }}
