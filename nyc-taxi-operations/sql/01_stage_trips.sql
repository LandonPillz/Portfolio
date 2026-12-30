-- A source-month contract avoids silently retaining misdated records.
-- ${SOURCE_FILE}, ${MONTH_START}, ${MONTH_END} are supplied by the pipeline.
CREATE OR REPLACE TEMP TABLE staged_trips AS
WITH typed AS (
    SELECT
        TRY_CAST(tpep_pickup_datetime AS TIMESTAMP) AS pickup_at,
        TRY_CAST(tpep_dropoff_datetime AS TIMESTAMP) AS dropoff_at,
        TRY_CAST(PULocationID AS INTEGER) AS pickup_zone_id,
        TRY_CAST(DOLocationID AS INTEGER) AS dropoff_zone_id,
        TRY_CAST(payment_type AS INTEGER) AS payment_type,
        TRY_CAST(trip_distance AS DOUBLE) AS distance_miles,
        TRY_CAST(fare_amount AS DECIMAL(18,2)) AS fare_amount,
        TRY_CAST(total_amount AS DECIMAL(18,2)) AS passenger_charge,
        TRY_CAST(tip_amount AS DECIMAL(18,2)) AS recorded_tip,
        TRY_CAST(passenger_count AS INTEGER) AS passenger_count,
        date_diff('second', tpep_pickup_datetime, tpep_dropoff_datetime) / 60.0 AS duration_minutes
    FROM read_parquet('${SOURCE_FILE}')
), classified AS (
    SELECT *, CASE
        WHEN pickup_at IS NULL OR dropoff_at IS NULL THEN '01 Missing timestamp'
        WHEN pickup_at < TIMESTAMP '${MONTH_START}' OR pickup_at >= TIMESTAMP '${MONTH_END}' THEN '02 Outside source month'
        WHEN payment_type IS NULL OR payment_type NOT IN (0,1,2) THEN '03 Non-paid or unknown payment'
        WHEN pickup_zone_id IS NULL OR dropoff_zone_id IS NULL
            OR pickup_zone_id NOT BETWEEN 1 AND 263 OR dropoff_zone_id NOT BETWEEN 1 AND 263 THEN '04 Unknown or outside zone'
        WHEN duration_minutes IS NULL OR duration_minutes < 1 OR duration_minutes > 180 THEN '05 Duration outside 1–180 min'
        WHEN distance_miles IS NULL OR NOT isfinite(distance_miles) OR distance_miles <= 0 OR distance_miles > 100 THEN '06 Distance outside (0,100] mi'
        WHEN distance_miles / (duration_minutes / 60.0) > 80 THEN '07 Implied speed above 80 mph'
        WHEN fare_amount IS NULL OR fare_amount <= 0 OR fare_amount > 500 THEN '08 Fare outside (0,500] USD'
        WHEN passenger_charge IS NULL OR passenger_charge < fare_amount OR passenger_charge > 1000 THEN '09 Inconsistent total charge'
        ELSE 'Eligible'
    END AS eligibility
    FROM typed
)
SELECT * FROM classified;

CREATE OR REPLACE TEMP VIEW eligible_trips AS
SELECT
    s.*, CAST(pickup_at AS DATE) AS pickup_date,
    EXTRACT(hour FROM pickup_at)::INTEGER AS pickup_hour,
    EXTRACT(isodow FROM pickup_at)::INTEGER AS weekday_id,
    CASE WHEN EXTRACT(isodow FROM pickup_at) >= 6 THEN 'Weekend' ELSE 'Weekday' END AS day_type,
    z.borough AS pickup_borough, z.zone AS pickup_zone,
    d.borough AS dropoff_borough, d.zone AS dropoff_zone,
    CASE WHEN pickup_zone_id IN (132,138) THEN 'Airport pickup' ELSE 'Other pickup' END AS service_segment
FROM staged_trips s
JOIN dim_zone z ON s.pickup_zone_id = z.zone_id
JOIN dim_zone d ON s.dropoff_zone_id = d.zone_id
WHERE eligibility = 'Eligible';
