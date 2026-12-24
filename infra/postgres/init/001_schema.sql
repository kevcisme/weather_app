-- Runs once, when the data folder is empty. Apply later changes by hand as numbered files.

CREATE TABLE readings (
    id                    bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    station               text        NOT NULL DEFAULT 'manoa',
    ts                    timestamptz NOT NULL,                 -- when it was measured
    ingested_at           timestamptz NOT NULL DEFAULT now(),   -- when it arrived; exports follow this
    source                text        NOT NULL CHECK (source IN ('sensor', 'mock')),
    temp_c                double precision NOT NULL,            -- calibrated, as recorded
    humidity              double precision NOT NULL,
    pressure              double precision NOT NULL,
    temp_from_humidity_c  double precision,                     -- uncalibrated sensor values
    temp_from_pressure_c  double precision,
    cpu_temp_c            double precision,
    calibration_offset_c  double precision,                     -- static offset used for temp_c
    issue                 text,                                 -- known problem, set by hand or by the importer
    -- Humidity may pass 100 slightly: the Sense HAT overshoots near saturation.
    is_valid              boolean NOT NULL GENERATED ALWAYS AS (
                              source = 'sensor'
                              AND issue IS NULL
                              AND pressure BETWEEN 870 AND 1085
                              AND humidity BETWEEN 0 AND 110
                              AND temp_c BETWEEN -20 AND 50
                          ) STORED,
    UNIQUE (station, ts)
);
CREATE INDEX readings_ingested_at_idx ON readings (ingested_at, id);

CREATE TABLE predictions (
    station        text        NOT NULL DEFAULT 'manoa',
    model_version  text        NOT NULL,
    made_at        timestamptz NOT NULL,
    step           integer     NOT NULL CHECK (step > 0),
    target_ts      timestamptz NOT NULL,
    temp_c         double precision NOT NULL,
    backfilled     boolean     NOT NULL DEFAULT false,
    ingested_at    timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (station, model_version, made_at, step)
);
COMMENT ON COLUMN predictions.target_ts IS
    'For lstm_v1_onnx this is the original label, which is wrong: steps were about 15 minutes, not 1 hour. See docs/KNOWN_ISSUES.md #1.';
