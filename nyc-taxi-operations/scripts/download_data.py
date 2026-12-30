"""Download official TLC monthly Parquet releases with an auditable manifest."""
from __future__ import annotations
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import time
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
SOURCE_PAGE = "https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page"

def download(item, directory):
    filename, url = item
    destination = directory / filename
    fetched = datetime.now(timezone.utc).isoformat()
    headers = {}
    if not destination.exists():
        for attempt in range(3):
            try:
                with urlopen(Request(url, headers={"User-Agent": "LandonPillar-Portfolio-Research/1.0"}), timeout=90) as response:
                    headers = dict(response.headers)
                    temporary = destination.with_suffix(destination.suffix + ".part")
                    with temporary.open("wb") as output:
                        while chunk := response.read(1024 * 1024):
                            output.write(chunk)
                    expected = response.headers.get("Content-Length")
                    if expected and temporary.stat().st_size != int(expected):
                        raise ValueError(f"Incomplete download: {filename}")
                    if filename.endswith(".parquet"):
                        with temporary.open("rb") as check:
                            if check.read(4) != b"PAR1":
                                raise ValueError(f"Invalid Parquet header: {filename}")
                            check.seek(-4, 2)
                            if check.read() != b"PAR1":
                                raise ValueError(f"Invalid Parquet footer: {filename}")
                    temporary.replace(destination)
                break
            except Exception:
                if attempt == 2:
                    raise
                time.sleep(2 ** attempt)
    digest = hashlib.sha256()
    with destination.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    print(f"Verified {filename}: {destination.stat().st_size:,} bytes", flush=True)
    return {"file": filename, "url": url, "source_page": SOURCE_PAGE,
            "bytes": destination.stat().st_size, "sha256": digest.hexdigest(),
            "verified_at_utc": fetched, "etag": headers.get("ETag"),
            "last_modified": headers.get("Last-Modified")}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw-dir", type=Path, default=ROOT / "data" / "raw")
    parser.add_argument("--year", type=int, default=2025)
    parser.add_argument("--months", type=int, nargs="+", default=list(range(1, 13)))
    args = parser.parse_args()
    if any(month not in range(1, 13) for month in args.months):
        parser.error("Months must be between 1 and 12.")
    args.raw_dir.mkdir(parents=True, exist_ok=True)
    items = [(f"yellow_tripdata_{args.year}-{month:02d}.parquet",
              f"https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_{args.year}-{month:02d}.parquet")
             for month in sorted(set(args.months))]
    items.append(("taxi_zone_lookup.csv", "https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv"))
    with ThreadPoolExecutor(max_workers=3) as executor:
        manifest = list(executor.map(lambda item: download(item, args.raw_dir), items))
    target = ROOT / "data" / "source_manifest.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps({"publisher": "NYC Taxi and Limousine Commission", "year": args.year,
                                 "files": manifest}, indent=2) + "\n", encoding="utf-8")
    print(f"Saved source manifest: {target}", flush=True)

if __name__ == "__main__":
    main()
