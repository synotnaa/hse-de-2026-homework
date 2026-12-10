CREATE TEMP TABLE eligible_weather ON COMMIT DROP AS
SELECT
    d.city,
    d.weather_date,
    d.temp_max_c,
    d.temp_min_c,
    d.precipitation_mm,
    d.source_as_of,
    d.batch_id,
    present.weather_date IS NULL AS is_new,
    (d.temp_max_c, d.temp_min_c, d.precipitation_mm) IS DISTINCT FROM
        (present.temp_max_c, present.temp_min_c, present.precipitation_mm) AS values_changed
FROM ods.weather_daily_typed AS d
LEFT JOIN ods.daily_weather AS present USING (city, weather_date)
WHERE d.batch_id = %(batch_id)s
    AND (present.source_as_of IS NULL OR d.source_as_of > present.source_as_of);

UPDATE ods.daily_weather_history AS history
SET valid_to = incoming.source_as_of
FROM eligible_weather AS incoming
WHERE (history.city, history.weather_date) = (incoming.city, incoming.weather_date)
    AND history.is_current AND incoming.values_changed;

INSERT INTO ods.daily_weather_history (
    city, weather_date, temp_max_c, temp_min_c, precipitation_mm, valid_from, source_batch_id
)
SELECT city, weather_date, temp_max_c, temp_min_c, precipitation_mm, source_as_of, batch_id
FROM eligible_weather WHERE values_changed;

INSERT INTO ods.daily_weather (
    city, weather_date, temp_max_c, temp_min_c, precipitation_mm, source_as_of, source_batch_id
)
SELECT city, weather_date, temp_max_c, temp_min_c, precipitation_mm, source_as_of, batch_id
FROM eligible_weather
ON CONFLICT (city, weather_date) DO UPDATE SET
    temp_max_c = excluded.temp_max_c,
    temp_min_c = excluded.temp_min_c,
    precipitation_mm = excluded.precipitation_mm,
    source_as_of = excluded.source_as_of,
    source_batch_id = excluded.source_batch_id;

INSERT INTO ods.applied_batches (batch_id) VALUES (%(batch_id)s);

SELECT
    count(*) FILTER (WHERE is_new),
    count(*) FILTER (WHERE NOT is_new AND values_changed),
    count(*) FILTER (WHERE NOT values_changed),
    (SELECT count(*) FROM ods.weather_daily_typed WHERE batch_id = %(batch_id)s) - count(*)
FROM eligible_weather;
