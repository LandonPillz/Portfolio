"""Idempotent, transaction-scoped monthly ingestion into a DuckDB reporting model."""
from __future__ import annotations
import argparse
import calendar
import hashlib
from datetime import date, timedelta
import json
from pathlib import Path
from string import Template
import time
import duckdb

ROOT = Path(__file__).resolve().parents[1]
TABLES = {"month_daily_zone":"fact_daily_zone", "month_explorer":"fact_explorer",
          "month_zone_summary":"fact_zone_summary", "month_routes":"fact_routes",
          "month_daily_segment":"fact_daily_segment", "month_quality":"data_quality",
          "month_sensitivity":"rule_sensitivity"}

def sql_path(path):
    return str(path.resolve()).replace("\\", "/").replace("'", "''")

def build(raw_dir, database, year=2025):
    database.parent.mkdir(parents=True, exist_ok=True)
    out = ROOT / "data" / "marts"
    out.mkdir(parents=True, exist_ok=True)
    conn = duckdb.connect(str(database))
    conn.execute("SET memory_limit='3GB'; SET threads=4; SET preserve_insertion_order=false;")
    conn.execute(f"CREATE OR REPLACE TABLE dim_zone AS SELECT LocationID::INTEGER AS zone_id, Borough AS borough, Zone AS zone, service_zone FROM read_csv_auto('{sql_path(raw_dir / 'taxi_zone_lookup.csv')}')")
    assert conn.execute("SELECT COUNT(*)=COUNT(DISTINCT zone_id) FROM dim_zone").fetchone()[0]
    manifest_path = ROOT / "data" / "source_manifest.json"
    source_manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {"files":[]}
    hashes = {item['file']:item['sha256'] for item in source_manifest['files']}
    conn.execute("CREATE TABLE IF NOT EXISTS ingestion_log(source_month VARCHAR PRIMARY KEY, source_sha256 VARCHAR, raw_rows BIGINT, eligible_rows BIGINT, loaded_at TIMESTAMP)")
    fingerprint = hashlib.sha256((raw_dir/'taxi_zone_lookup.csv').read_bytes())
    for script in sorted((ROOT/'sql').glob('*.sql')):
        fingerprint.update(script.read_bytes())
    for month in range(1,13):
        source_month = f"{year}-{month:02d}"
        filename = f"yellow_tripdata_{source_month}.parquet"
        file = raw_dir / filename
        if not file.exists():
            raise FileNotFoundError(f"Missing official release: {file}. Run download_data.py first.")
        with file.open('rb') as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        if digest != hashes.get(filename):
            raise ValueError(f"Source mismatch: {filename}. Check the manifest.")
        previous = conn.execute("SELECT source_sha256 FROM ingestion_log WHERE source_month=?", [source_month]).fetchone()
        marker=database.with_suffix('.rules')
        if previous and previous[0] == digest and marker.exists() and marker.read_text()==fingerprint.hexdigest():
            print(f"Unchanged partition {source_month}; retained existing marts", flush=True)
            continue
        start = date(year,month,1)
        end = start + timedelta(days=calendar.monthrange(year,month)[1])
        params = dict(SOURCE_FILE=sql_path(file),MONTH=source_month,MONTH_START=start.isoformat(),MONTH_END=end.isoformat())
        began = time.perf_counter()
        conn.execute("BEGIN TRANSACTION")
        try:
            for sql_name in ["01_stage_trips.sql","02_build_marts.sql"]:
                conn.execute(Template((ROOT / "sql" / sql_name).read_text(encoding="utf-8")).substitute(params))
            for temporary, target in TABLES.items():
                conn.execute(f"CREATE TABLE IF NOT EXISTS {target} AS SELECT * FROM {temporary} WHERE FALSE")
                conn.execute(f"DELETE FROM {target} WHERE source_month=?", [source_month])
                conn.execute(f"INSERT INTO {target} SELECT * FROM {temporary}")
            counts = conn.execute("SELECT COUNT(*), COUNT(*) FILTER(WHERE eligibility='Eligible') FROM staged_trips").fetchone()
            joined_count = conn.execute("SELECT COUNT(*) FROM eligible_trips").fetchone()[0]
            assert joined_count == counts[1], "Zone lookup join lost or multiplied eligible trips"
            conn.execute("INSERT OR REPLACE INTO ingestion_log VALUES(?,?,?,?,current_timestamp)", [source_month,hashes.get(filename),*counts])
            conn.execute("COMMIT")
            print(f"{source_month}: {counts[0]:,} raw -> {counts[1]:,} eligible ({time.perf_counter()-began:.1f}s)",flush=True)
        except Exception:
            conn.execute("ROLLBACK")
            raise
    conn.execute(f"CREATE OR REPLACE TABLE dim_date AS SELECT d::DATE AS pickup_date, strftime(d,'%Y-%m') AS source_month, month(d)::INTEGER AS month_number, strftime(d,'%b') AS month_name, isodow(d)::INTEGER AS weekday_id, dayname(d) AS weekday_name, CASE WHEN isodow(d)>=6 THEN 'Weekend' ELSE 'Weekday' END AS day_type FROM generate_series(DATE '{year}-01-01', DATE '{year}-12-31', INTERVAL 1 DAY) dates(d)")
    conn.execute((ROOT / "sql" / "03_analysis.sql").read_text(encoding="utf-8"))
    exports = {
        "dim_zone":"SELECT * FROM dim_zone ORDER BY zone_id",
        "dim_date":"SELECT * FROM dim_date ORDER BY pickup_date",
        "fact_daily_zone":"SELECT * FROM fact_daily_zone ORDER BY pickup_date,zone_id",
        "monthly_performance":"SELECT * FROM monthly_performance ORDER BY source_month",
        "daily_demand":"SELECT * FROM daily_demand ORDER BY pickup_date",
        "zone_opportunities":"SELECT * FROM zone_opportunities ORDER BY demand_rank,zone_id",
        "route_economics":"SELECT * FROM route_economics ORDER BY trips DESC",
        "fact_explorer":"SELECT * FROM fact_explorer ORDER BY source_month,pickup_borough,weekday_id,pickup_hour,service_segment",
        "fact_zone_summary":"SELECT * FROM fact_zone_summary ORDER BY source_month,zone_id,day_type",
        "fact_daily_segment":"SELECT * FROM fact_daily_segment ORDER BY pickup_date,service_segment",
        "data_quality":"SELECT * FROM data_quality ORDER BY source_month,eligibility",
        "rule_sensitivity":"SELECT * FROM rule_sensitivity ORDER BY source_month",
        "ingestion_log":"SELECT * FROM ingestion_log ORDER BY source_month",
    }
    for name, query in exports.items():
        conn.execute(f"COPY ({query}) TO '{sql_path(out / (name+'.csv'))}' (HEADER, DELIMITER ',')")
    checks = []
    def check(name, passed, observed):
        checks.append(dict(name=name,passed=bool(passed),observed=observed))
    raw, eligible = conn.execute("SELECT SUM(raw_rows),SUM(eligible_rows) FROM ingestion_log").fetchone()
    check("12 source months",conn.execute("SELECT COUNT(*) FROM ingestion_log").fetchone()[0]==12,conn.execute('SELECT COUNT(*) FROM ingestion_log').fetchone()[0])
    check("All calendar days present",conn.execute("SELECT COUNT(*) FROM daily_demand").fetchone()[0]==365,conn.execute("SELECT COUNT(*) FROM daily_demand").fetchone()[0])
    for table in ["fact_daily_zone","fact_explorer","fact_zone_summary","fact_daily_segment"]:
        value = conn.execute(f"SELECT SUM(trips) FROM {table}").fetchone()[0]
        check(f"{table} trip reconciliation",value==eligible,int(value))
    check("Raw disposition reconciliation",conn.execute("SELECT SUM(records) FROM data_quality").fetchone()[0]==raw,int(raw))
    duplicate_keys = conn.execute("SELECT COUNT(*) FROM (SELECT pickup_date,zone_id,COUNT(*) n FROM fact_daily_zone GROUP BY ALL HAVING n>1)").fetchone()[0]
    check("Unique daily-zone grain",duplicate_keys==0,duplicate_keys)
    key_gaps = conn.execute("SELECT COUNT(*) FROM fact_daily_zone f LEFT JOIN dim_zone z USING(zone_id) LEFT JOIN dim_date d USING(pickup_date) WHERE z.zone_id IS NULL OR d.pickup_date IS NULL").fetchone()[0]
    check("Fact foreign keys resolve",key_gaps==0,key_gaps)
    qa = {"raw_records":int(raw),"eligible_trips":int(eligible),"excluded_records":int(raw-eligible),"retention_rate":eligible/raw,"checks":checks}
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "quality_report.json").write_text(json.dumps(qa,indent=2)+"\n",encoding="utf-8")
    conn.close()
    marker.write_text(fingerprint.hexdigest())
    if not all(item['passed'] for item in checks):
        raise AssertionError("Data validation failed. Inspect reports/quality_report.json.")
    print(json.dumps(qa,indent=2),flush=True)

if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--raw-dir",type=Path,default=ROOT/"data"/"raw")
    parser.add_argument("--database",type=Path,default=ROOT/"data"/"warehouse.duckdb")
    parser.add_argument("--year",type=int,default=2025)
    args=parser.parse_args()
    build(args.raw_dir,args.database,args.year)
