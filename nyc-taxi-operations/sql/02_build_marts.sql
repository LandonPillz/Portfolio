-- Additive facts retain numerators and denominators, avoiding averages of averages.
CREATE OR REPLACE TEMP TABLE month_daily_zone AS
SELECT '${MONTH}' AS source_month, pickup_date, pickup_zone_id AS zone_id,
       COUNT(*)::BIGINT AS trips, SUM(fare_amount)::DOUBLE AS fare_amount,
       SUM(passenger_charge)::DOUBLE AS passenger_charges,
       SUM(distance_miles) AS distance_miles, SUM(duration_minutes) AS occupied_minutes,
       COUNT(*) FILTER (WHERE payment_type=1) AS card_trips,
       COUNT(*) FILTER (WHERE payment_type=2) AS cash_trips,
       COUNT(*) FILTER (WHERE payment_type=0) AS flex_trips,
       COUNT(*) FILTER (WHERE payment_type=1 AND recorded_tip>=0) AS card_tip_known_trips,
       SUM(CASE WHEN payment_type=1 AND recorded_tip>=0 THEN recorded_tip ELSE 0 END)::DOUBLE AS known_card_tips,
       SUM(CASE WHEN payment_type=1 AND recorded_tip>=0 THEN fare_amount ELSE 0 END)::DOUBLE AS known_card_fares
FROM eligible_trips GROUP BY ALL;

CREATE OR REPLACE TEMP TABLE month_explorer AS
SELECT '${MONTH}' AS source_month, pickup_borough, day_type, weekday_id, pickup_hour, service_segment,
       COUNT(*)::BIGINT AS trips, SUM(fare_amount)::DOUBLE AS fare_amount,
       SUM(passenger_charge)::DOUBLE AS passenger_charges,
       SUM(distance_miles) AS distance_miles, SUM(duration_minutes) AS occupied_minutes
FROM eligible_trips GROUP BY ALL;

CREATE OR REPLACE TEMP TABLE month_zone_summary AS
SELECT '${MONTH}' AS source_month, pickup_zone_id AS zone_id, pickup_borough, pickup_zone, day_type,
       COUNT(*)::BIGINT AS trips, SUM(fare_amount)::DOUBLE AS fare_amount,
       SUM(duration_minutes) AS occupied_minutes, SUM(distance_miles) AS distance_miles
FROM eligible_trips GROUP BY ALL;

CREATE OR REPLACE TEMP TABLE month_routes AS
SELECT '${MONTH}' AS source_month, pickup_zone_id, dropoff_zone_id, service_segment,
       COUNT(*)::BIGINT AS trips, SUM(fare_amount)::DOUBLE AS fare_amount,
       SUM(duration_minutes) AS occupied_minutes, SUM(distance_miles) AS distance_miles
FROM eligible_trips
WHERE pickup_zone_id IN (132,138) OR dropoff_zone_id IN (132,138)
GROUP BY ALL;

CREATE OR REPLACE TEMP TABLE month_daily_segment AS
SELECT '${MONTH}' AS source_month, pickup_date, service_segment,
       COUNT(*)::BIGINT AS trips, SUM(fare_amount)::DOUBLE AS fare_amount,
       SUM(duration_minutes) AS occupied_minutes
FROM eligible_trips GROUP BY ALL;

CREATE OR REPLACE TEMP TABLE month_quality AS
SELECT '${MONTH}' AS source_month, eligibility, COUNT(*)::BIGINT AS records
FROM staged_trips GROUP BY ALL;

CREATE OR REPLACE TEMP TABLE month_sensitivity AS
-- Hold every other rule constant; widen duration and speed only.
SELECT '${MONTH}' AS source_month,
 COUNT(*) FILTER (WHERE eligibility='Eligible') AS strict_trips,
 COUNT(*) FILTER (WHERE pickup_at>=TIMESTAMP '${MONTH_START}' AND pickup_at<TIMESTAMP '${MONTH_END}'
   AND payment_type IN (0,1,2) AND pickup_zone_id BETWEEN 1 AND 263 AND dropoff_zone_id BETWEEN 1 AND 263
   AND duration_minutes BETWEEN 0.5 AND 240 AND distance_miles>0 AND distance_miles<=100
   AND distance_miles/(duration_minutes/60.0)<=100 AND fare_amount>0 AND fare_amount<=500
   AND passenger_charge>=fare_amount AND passenger_charge<=1000) AS relaxed_trips,
 COUNT(*) FILTER (WHERE passenger_count IS NULL) AS missing_passenger_count,
 COUNT(*) FILTER (WHERE payment_type=1 AND recorded_tip IS NULL) AS missing_card_tip,
 COUNT(*) FILTER (WHERE fare_amount<0 OR passenger_charge<0) AS negative_money_rows
FROM staged_trips;
