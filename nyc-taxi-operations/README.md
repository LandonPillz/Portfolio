# Is the airport queue worth the wait?
### New York City yellow taxi operations • 2025

[Interactive dashboard](https://landonpillz.github.io/Portfolio/nyc-taxi-operations/docs/) · [Excel scenario model](Airport.xlsx) · [Power BI project](powerbi) · [Methods and limitations](reports/methodology.md)

**Recommendation** — Measure airport turnaround before expanding coverage. At JFK and LaGuardia, base fares averaged $83.56 per occupied hour versus $65.83 elsewhere. Just **10.5 additional minutes per airport trip** would close that gap if other trips incurred zero idle time. At an illustrative 15 minutes, airport fares fall to $60.35 per service hour. The TLC records do not measure queue time.

![Interactive operations report](preview.png)

## What the data support

|2025 pickup group|Trips|Fare per trip|Minutes per trip|Fare per occupied hour|
|---|---:|---:|---:|---:|
|JFK and LaGuardia|2,841,264|$54.33|39.0|$83.56|
|Other zones|40,187,316|$17.14|15.6|$65.83|

* Airport pickups generated 18.3% of base fares from 6.6% of eligible trips. [Segment results](data/marts/segment_economics.csv)
* Ten zones accounted for 34.9% of pickups. Upper East Side South led with 1.96 million. The busiest hour citywide was 6–7 pm. Inspect the dashboard heatmap before scheduling a local pilot. [Zone ranking](data/marts/zone_opportunities.csv)
* Ridge regression reduced Q4 weighted absolute percentage error from 13.95% to 6.57% versus repeating the prior week. That is a 52.9% relative reduction in historical error. This simulation assumes daily internal data access. Monthly public files arrive too late for next-day dispatch. [Forecast evaluation](reports/forecast_evaluation.json)

## Proposed field test

For four weeks, pair comparable shifts by weekday, start time and operating area. Randomize airport versus usual staging within each pair where permitted. Record assignment, compliance, queue minutes, empty miles, paid minutes, operating costs and completed trips. Compare net earnings per scheduled hour by assigned strategy, with driver-clustered uncertainty. Track non-airport wait times and cancellations as service safeguards. Expand only if the earnings gain survives costs and service stays within pre-agreed limits. No field test has been run.

## Reproduce the analysis

Python 3.11, from this directory, in a fresh virtual environment. Allow space for about 790 MB of source releases and working storage. Keep the original manifest for comparison with any revised releases.

```sh
python -m pip install -r requirements.txt
python scripts/download_data.py
python scripts/build_warehouse.py
python scripts/analyze.py
python -m unittest discover -s tests
```

1. [Python ingestion](scripts/download_data.py) retrieves all 12 official Parquet files and the zone lookup. Compare byte counts and digests in the [source manifest](data/source_manifest.json). Downloads reuse existing files. To retrieve revisions, start with a fresh raw directory.
2. [DuckDB SQL](sql) types and classifies each row, joins both zone keys, builds aggregate tables and ranks zones with window functions. A transaction replaces each changed month. Use a fresh database after changing the year or pipeline structure. The published analysis is specific to 2025.
3. [Python analysis](scripts/analyze.py) performs paired block resampling and rolling one-day model evaluation. Open docs/index.html directly after the build. The dashboard runs locally without an account.
4. Open Airport.xlsx and vary C13 on the first tab. For a new snapshot replace the two segment rows and the twelve monthly rows in columns C–E using trips, fare_amount and occupied_minutes. Keep airport first. Both reconciliation differences should be zero.
5. Download the [repository ZIP](https://github.com/LandonPillz/nyc-taxi-operations/archive/refs/heads/main.zip), extract it and open powerbi/Taxi.pbip in Power BI Desktop. Refresh using anonymous access to raw.githubusercontent.com. The Power Query imports reference this public snapshot. For a fork, change the three source URLs in model.bim. The report definitions passed Microsoft JSON schema validation. Desktop rendering and refresh remain unverified.

The web dashboard is a separate JavaScript implementation. Published files contain aggregates only. Source records come from [NYC TLC](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page). This independent portfolio study was developed with AI assistance.
