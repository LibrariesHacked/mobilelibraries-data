# How to run the scripts

## 1. Refresh one council

Each active council has a script in `scripts/<council>.py` that downloads its timetable, saves raw files to `raw/<council>/<YYYY-MM-DD>/`, standardises times and repeat rules, looks up coordinates (5 dp), and writes `data/<council>.csv`:

```bash
python scripts/conwy.py
python scripts/peterborough.py
python scripts/highland.py
```

## 2. Combine nationwide files

```bash
python scripts/combine.py
```

Builds:

* `data/uk_mobile_library_stops.csv` / `.geojson` (8,463 scheduled stops across 8,275 distinct locations)
* `data/uk_mobile_library_stops_accuracy.csv` (5-tier location accuracy)
* `data/uk_mobile_library_routes.csv` / `.geojson` (combined road routes)
* `data/library-services.csv` (council lookup copied from `services.csv`)
* `data/summary.json` (national and per-council stats, coverage, and accuracy)

## 3. Build road routes

```bash
python scripts/routing.py --authority shropshire
python scripts/routing.py --all
python scripts/routing.py --authority somerset --force
```

See [driving routes between stops](routing.md).

## 4. Fix stop locations

```bash
python scripts/upgrade_coordinates.py --authority leicestershire --limit 50
python scripts/manual_geocode.py --export-queue
python scripts/manual_geocode.py --import-queue data/geocoding_review_queue.csv
```

See [location and map coordinates](geocoding.md).
