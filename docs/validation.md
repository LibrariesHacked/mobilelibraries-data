# Data checking and quality

## 1. Automated check suite

```bash
python scripts/validate.py
```

Checks the resources in [`datapackage.json`](../datapackage.json) and the authority stop files:

* **Table schema:** Checks column types, required fields, formats, and council links (`data/library-services.csv`).
* **Coordinates:** Requires 5 decimal places (`^-?\d+\.\d{5}$`) within UK/Ireland bounds.
* **Visit rules:** Checks `frequency` matches supported RFC 5545 RRULEs and that `start` falls on the stated weekday or monthly rule. This does not establish that the date or recurrence phase matches the council's real visits.
* **Exceptions:** Allows only empty values or comma-separated `YYYY-MM-DD` dates (no free text).
* **Times & dates:** Checks `arrival <= departure`, `start <= end` (when `end` is given), and reports stop records with an end date that has passed or is within 30 days. A blank `end` cannot be checked for expiry; one expired stop does not mean the whole service has ended.
* **Clean text:** Rejects multi-line cells, unmatched brackets `(` / `)`, and broken characters (`â€™`, `â€“`, `Â`, `RichaRoad`, `UndeRoad`).
* **Route links and geometry:** Checks authority road legs against known routes and stops, validates their lines, and flags endpoints more than 1 km from their stops.

## 2. Direct Frictionless checks

```bash
python -m frictionless validate datapackage.json
python -m frictionless validate data/conwy.csv --schema schemas/mobile-library-stops.json
```

## 3. Continuous integration

[`.github/workflows/monitor.yml`](../.github/workflows/monitor.yml) runs these checks automatically on every push and pull request.
