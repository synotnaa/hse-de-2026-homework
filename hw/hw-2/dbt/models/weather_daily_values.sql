with batches as (
    select batch_id, city, source_as_of, payload -> 'daily' as daily
    from {{ source('weather_raw', 'weather_batches') }}
)

select
    batch_id,
    city,
    source_as_of,
    day.position::integer as row_number,
    day.value as weather_date_json,
    daily -> 'temperature_2m_max' -> (day.position::integer - 1) as temp_max_json,
    daily -> 'temperature_2m_min' -> (day.position::integer - 1) as temp_min_json,
    daily -> 'precipitation_sum' -> (day.position::integer - 1) as precipitation_json
from batches
cross join lateral jsonb_array_elements(
    case when jsonb_typeof(daily -> 'time') = 'array' then daily -> 'time' else '[]'::jsonb end
) with ordinality as day(value, position)
