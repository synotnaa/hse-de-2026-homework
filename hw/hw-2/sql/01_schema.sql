BEGIN;

CREATE EXTENSION btree_gist;
CREATE SCHEMA stg;
CREATE SCHEMA ods;

CREATE TABLE stg.weather_batches (
    batch_id text PRIMARY KEY,
    city text NOT NULL CHECK (btrim(city) <> ''),
    date_from date NOT NULL,
    date_to date NOT NULL CHECK (date_to >= date_from),
    source_as_of timestamptz NOT NULL UNIQUE,
    file_sha256 text NOT NULL,
    loaded_at timestamptz NOT NULL DEFAULT now(),
    payload jsonb NOT NULL
);

CREATE TABLE ods.applied_batches (
    batch_id text PRIMARY KEY REFERENCES stg.weather_batches (batch_id),
    applied_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE ods.daily_weather (
    city text NOT NULL,
    weather_date date NOT NULL,
    temp_max_c numeric NOT NULL,
    temp_min_c numeric NOT NULL,
    precipitation_mm numeric NOT NULL CHECK (precipitation_mm >= 0),
    source_as_of timestamptz NOT NULL,
    source_batch_id text NOT NULL REFERENCES stg.weather_batches (batch_id),
    PRIMARY KEY (city, weather_date),
    CHECK (temp_min_c <= temp_max_c)
);

CREATE TABLE ods.daily_weather_history (
    city text NOT NULL,
    weather_date date NOT NULL,
    temp_max_c numeric NOT NULL,
    temp_min_c numeric NOT NULL,
    precipitation_mm numeric NOT NULL,
    valid_from timestamptz NOT NULL,
    valid_to timestamptz,
    is_current boolean GENERATED ALWAYS AS (valid_to IS NULL) STORED,
    source_batch_id text NOT NULL REFERENCES stg.weather_batches (batch_id),
    PRIMARY KEY (city, weather_date, valid_from),
    CHECK (valid_to > valid_from),
    EXCLUDE USING gist (
        city WITH =,
        weather_date WITH =,
        tstzrange(valid_from, valid_to, '[)') WITH &&
    )
);

CREATE UNIQUE INDEX daily_weather_history_current_key
    ON ods.daily_weather_history (city, weather_date) WHERE is_current;

COMMIT;
