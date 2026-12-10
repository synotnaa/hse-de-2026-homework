SELECT
    b.batch_id, b.date_from, b.date_to, b.source_as_of, b.file_sha256,
    b.payload -> 'daily' -> 'time' AS source_dates,
    a.batch_id IS NOT NULL AS applied
FROM stg.weather_batches AS b
LEFT JOIN ods.applied_batches AS a USING (batch_id)
ORDER BY b.batch_id;

SELECT count(*) AS ods_rows,
    count(DISTINCT (city, weather_date)) AS distinct_ods_keys,
    md5(jsonb_agg(to_jsonb(d) ORDER BY city, weather_date)::text) AS ods_checksum
FROM ods.daily_weather AS d;

SELECT count(*) AS history_rows,
    count(DISTINCT (city, weather_date, valid_from)) AS distinct_history_keys,
    count(*) FILTER (WHERE is_current) AS current_versions,
    md5(jsonb_agg(to_jsonb(h) ORDER BY city, weather_date, valid_from)::text) AS history_checksum
FROM ods.daily_weather_history AS h;

SELECT count(*) AS overlapping_intervals
FROM ods.daily_weather_history AS a
JOIN ods.daily_weather_history AS b USING (city, weather_date)
WHERE a.valid_from < b.valid_from
    AND tstzrange(a.valid_from, a.valid_to, '[)') && tstzrange(b.valid_from, b.valid_to, '[)');

SELECT city, weather_date, temp_max_c, temp_min_c, precipitation_mm, source_batch_id
FROM ods.daily_weather ORDER BY city, weather_date;

SELECT city, weather_date, temp_max_c, valid_from, valid_to, is_current, source_batch_id
FROM ods.daily_weather_history WHERE weather_date = DATE '2024-01-03'
ORDER BY city, valid_from;
