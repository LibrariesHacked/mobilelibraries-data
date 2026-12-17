# Data checking and quality

## 1. Automated check suite

```bash
python scripts/validate.py
```

Checks all 56 files in [`datapackage.json`](../datapackage.json) and all 8,461 stops:

* **Table schema:** Checks column types, required fields, formats, and council links (`data/library-services.csv`).
* **Coordinates:** Requires 5 decimal places (`^-?\d+\.\d{5}$`) within UK/Ireland bounds.
* **Visit rules:** Checks `frequency` matches RFC 5545 RRULEs (`FREQ=WEEKLY;INTERVAL=N` or `FREQ=MONTHLY;BYDAY=...`) and that `start` falls on the row's `day` (or the stated nth weekday), so the rule expands to real visit dates.
* **Exceptions:** Allows only empty values or comma-separated `YYYY-MM-DD` dates (no free text).
* **Times & dates:** Checks `arrival <= departure`, `start <= end` (when `end` is given), and warns on expired or <30-day expiring timetables (a blank `end` is never flagged).
* **Clean text:** Rejects multi-line cells, unmatched brackets `(` / `)`, and broken characters (`â€™`, `â€“`, `Â`, `RichaRoad`, `UndeRoad`).
* **Route links:** Confirms every road leg in `uk_mobile_library_routes.csv` matches a known route and stop.

## 2. Direct Frictionless checks

```bash
python -m frictionless validate datapackage.json
python -m frictionless validate data/conwy.csv --schema schemas/mobile-library-stops.json
```

## 3. Continuous integration

[`.github/workflows/monitor.yml`](../.github/workflows/monitor.yml) runs these checks automatically on every push and pull request.
