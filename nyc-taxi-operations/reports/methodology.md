# Methods and decision limits

## Population

[NYC TLC monthly releases](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page) contain vendor submissions. The [yellow taxi dictionary](https://www.nyc.gov/assets/tlc/downloads/pdf/data_dictionary_trip_records_yellow.pdf) defines meter times, zone IDs, payment codes and fare components. Raw timestamps are treated as local wall time. Daylight saving transitions can distort elapsed time and the repeated or missing hour. There is no reliable trip identifier for deduplicating identical observations.

[Classification SQL](../sql/01_stage_trips.sql) assigns one first failure per record. Both timestamps must exist, pickup must match the file month, and payment codes must be flex, credit or cash. Both zone IDs must lie in 1–263. JFK and LaGuardia pickups use IDs 132 and 138. Trips ending at airports from other origins count as other pickups. Outside and unknown IDs 264–265 are excluded. These choices can change the airport mix and exclude legitimate trips.

Duration must be 1–180 minutes, distance positive through 100 miles and implied speed at most 80 mph. Base fare must be positive through $500 and passenger total between fare and $1,000. These are analytical cutoffs. Wider duration and speed limits added 36,513 trips. That checks volume sensitivity only. The [disposition table](../data/marts/data_quality.csv) includes excluded rows and the [rule audit](../data/marts/rule_sensitivity.csv) separately counts missing and negative fields. Missing passenger counts do not disqualify trips. Cash tips are unobserved.

## Grain and measures

Power BI uses one row per active pickup date and pickup zone, joined many-to-one to Calendar and Zones. The browser uses two parallel summaries, one by month, borough, day type, weekday, hour and airport segment and another by month, zone and day type. Joining these summaries directly would multiply counts. The heatmap divides each cell by the number of calendar occurrences of that weekday. Recorded pickups reflect supply as well as requests.

Base fares use fare_amount. Passenger totals include other charges. Divide aggregate fares by trips for average fare or by aggregate occupied minutes and multiply by 60 for the hourly rate. Queue break-even in minutes equals 60 × airport mean fare / other hourly rate − airport mean duration. With additional non-airport idle time the reference rate falls and break-even rises. The web slider and Excel assume zero other idle time. No profit or causal effect can be inferred.

The observed hourly difference was $17.72. A descriptive 95% interval of $16.24–$19.18 comes from 2,000 paired circular moving-block resamples of daily fare and duration sums. Draw seven-day blocks with replacement, truncate to 365 dates and recompute both ratios for each draw. Pairing holds citywide dates common. One year cannot establish stability across years or eliminate route selection bias.

## Forecast design

[Source](../scripts/analyze.py) and [daily predictions](all_model_predictions.csv). The first 28 days supply historical lags. Weekly expanding refits use outcomes strictly earlier than the forecast date. Each prediction uses the previous day's observed total, even between refits. This represents a rolling one-day horizon. September chooses the smallest weighted absolute percentage error (WAPE). Q4 scores the selected specification as new actuals become available. There are 92 evaluation dates, independent of the number of trip rows.

Candidates include the prior week, the mean of four prior matching weekdays, standardized ridge regression and histogram gradient boosting. Both regressors use lags, prior rolling means, weekday indicators, annual sine and cosine and a time trend. One annual cycle gives limited evidence on seasonality. Holiday and weather shocks warrant separate review.

WAPE divides total absolute errors by actual trips. MAE averages absolute daily errors. Bias divides total forecast minus actual by total actual. The selected model missed by 8,115 trips per day on average. September's empirical 80th percentile absolute error sets a fixed band of ±11,318 trips. It covered 74 of 92 Q4 dates. Serial dependence and a short calibration period limit generalization. Revalidate on another year before operational use.
