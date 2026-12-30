-- Window functions turn aggregate facts into interpretable performance measures.
CREATE OR REPLACE VIEW monthly_performance AS
WITH monthly AS (
  SELECT source_month, SUM(trips) AS trips, SUM(fare_amount) AS fare_amount,
         SUM(passenger_charges) AS passenger_charges, SUM(occupied_minutes) AS occupied_minutes,
         SUM(distance_miles) AS distance_miles,
         SUM(card_trips) AS card_trips, SUM(cash_trips) AS cash_trips, SUM(flex_trips) AS flex_trips
  FROM fact_daily_zone GROUP BY source_month
)
SELECT *, fare_amount / NULLIF(trips,0) AS fare_per_trip,
       60 * fare_amount / NULLIF(occupied_minutes,0) AS fare_per_occupied_hour,
       trips / NULLIF(LAG(trips) OVER (ORDER BY source_month),0) - 1 AS trip_growth_mom,
       SUM(trips) OVER (ORDER BY source_month ROWS UNBOUNDED PRECEDING) AS cumulative_trips
FROM monthly;

CREATE OR REPLACE VIEW zone_opportunities AS
WITH zones AS (
 SELECT f.zone_id, z.borough, z.zone, SUM(trips) AS trips,
        SUM(fare_amount) AS fare_amount, SUM(occupied_minutes) AS occupied_minutes
 FROM fact_daily_zone f JOIN dim_zone z USING(zone_id) GROUP BY ALL
)
SELECT *, RANK() OVER (ORDER BY trips DESC) AS demand_rank,
       trips::DOUBLE / SUM(trips) OVER () AS market_share,
       SUM(trips) OVER (ORDER BY trips DESC, zone_id ROWS UNBOUNDED PRECEDING)::DOUBLE / SUM(trips) OVER () AS cumulative_share,
       fare_amount / NULLIF(trips,0) AS fare_per_trip,
       60*fare_amount / NULLIF(occupied_minutes,0) AS fare_per_occupied_hour
FROM zones;

CREATE OR REPLACE VIEW daily_demand AS
SELECT pickup_date, SUM(trips)::BIGINT AS trips, SUM(fare_amount) AS fare_amount,
       SUM(occupied_minutes) AS occupied_minutes, SUM(distance_miles) AS distance_miles
FROM fact_daily_zone GROUP BY pickup_date;

CREATE OR REPLACE VIEW route_economics AS
SELECT r.pickup_zone_id, p.zone AS pickup_zone, r.dropoff_zone_id, d.zone AS dropoff_zone,
       r.service_segment, SUM(trips)::BIGINT AS trips, SUM(fare_amount) AS fare_amount,
       SUM(occupied_minutes) AS occupied_minutes,
       SUM(fare_amount)/SUM(trips) AS fare_per_trip,
       SUM(occupied_minutes)/SUM(trips) AS minutes_per_trip,
       60*SUM(fare_amount)/SUM(occupied_minutes) AS fare_per_occupied_hour
FROM fact_routes r JOIN dim_zone p ON r.pickup_zone_id=p.zone_id
JOIN dim_zone d ON r.dropoff_zone_id=d.zone_id
GROUP BY ALL HAVING SUM(trips)>=1000;
