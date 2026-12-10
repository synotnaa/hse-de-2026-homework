WITH batch AS (
    SELECT * FROM stg.weather_batches WHERE batch_id = %(batch_id)s
), days AS (
    SELECT * FROM ods.weather_daily_typed WHERE batch_id = %(batch_id)s
), stats AS (
    SELECT
        count(DISTINCT weather_date) AS unique_dates,
        count(*) FILTER (WHERE weather_date IS NOT NULL) AS dated_rows,
        count(*) FILTER (
            WHERE weather_date IS NULL OR temp_max_c IS NULL
                OR temp_min_c IS NULL OR precipitation_mm IS NULL
        ) AS missing_fields,
        count(*) FILTER (
            WHERE temp_min_c > temp_max_c OR precipitation_mm < 0
                OR temp_min_c < -100 OR temp_max_c > 65
        ) AS invalid_weather,
        count(*) FILTER (WHERE weather_date NOT BETWEEN date_from AND date_to) AS outside_period
    FROM batch JOIN days USING (batch_id)
)
SELECT rules.rule, rules.violations
FROM batch CROSS JOIN stats
CROSS JOIN LATERAL (VALUES
    ('arrays_match_period', CASE WHEN EXISTS (
        SELECT 1
        FROM unnest(ARRAY['time', 'temperature_2m_max', 'temperature_2m_min', 'precipitation_sum']) AS fields(field)
        CROSS JOIN LATERAL (SELECT batch.payload -> 'daily' -> fields.field AS entries) AS daily
        WHERE CASE WHEN jsonb_typeof(daily.entries) = 'array'
            THEN jsonb_array_length(daily.entries) <> batch.date_to - batch.date_from + 1
            ELSE true END
    ) THEN 1 ELSE 0 END),
    ('source_units', CASE WHEN batch.payload -> 'daily_units' IS DISTINCT FROM
        '{"time":"iso8601","temperature_2m_max":"°C","temperature_2m_min":"°C","precipitation_sum":"mm"}'::jsonb
        THEN 1 ELSE 0 END),
    ('unique_day', stats.dated_rows - stats.unique_dates),
    ('required_fields', stats.missing_fields),
    ('weather_range', stats.invalid_weather),
    ('period_coverage', CASE WHEN stats.unique_dates = batch.date_to - batch.date_from + 1
        AND stats.outside_period = 0 THEN 0 ELSE 1 END)
) AS rules(rule, violations);
