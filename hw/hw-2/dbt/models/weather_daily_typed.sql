with days as (
    select *, weather_date_json #>> '{}' as date_text
    from {{ ref('weather_daily_values') }}
)

select
    batch_id,
    city,
    source_as_of,
    row_number,
    case when date_text ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$' and pg_input_is_valid(date_text, 'date')
        then date_text::date end as weather_date,
    case when jsonb_typeof(temp_max_json) = 'number' then temp_max_json::numeric end as temp_max_c,
    case when jsonb_typeof(temp_min_json) = 'number' then temp_min_json::numeric end as temp_min_c,
    case when jsonb_typeof(precipitation_json) = 'number' then precipitation_json::numeric end as precipitation_mm
from days
