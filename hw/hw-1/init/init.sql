CREATE SCHEMA IF NOT EXISTS stg;

CREATE TABLE IF NOT EXISTS stg.daily_weather (
    city TEXT NOT NULL,
    weather_date DATE NOT NULL,
    temp_max_c NUMERIC(5, 1) NOT NULL,
    temp_min_c NUMERIC(5, 1) NOT NULL,
    precipitation_mm NUMERIC(6, 2) NOT NULL,
    PRIMARY KEY (city, weather_date),
    CHECK (temp_min_c <= temp_max_c),
    CHECK (precipitation_mm >= 0)
);
