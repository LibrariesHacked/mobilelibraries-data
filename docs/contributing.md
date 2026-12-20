---
---

# How to contribute

## 1. Add or update a council script

Create or edit `scripts/<council_slug>.py` using helpers from [`scripts/_common.py`](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/scripts/_common.py) and [`scripts/geocoder.py`](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/scripts/geocoder.py):

```python
from _common import (
    create_mobile_library_file, save_raw, get_html,
    clean_time_24h, parse_time_range, normalise_postcode,
    batch_lookup_postcodes, validate_dataset
)
from geocoder import Geocoder
```

Checklist:

* Output all 19 columns in [`docs/schema.md`](schema.md).
* Save raw source files (HTML, PDF, DOCX, JSON, KML) to `raw/<council>/<YYYY-MM-DD>/` with `save_raw()`.
* Set `start` from the source: the earliest listed visit date, or `first_visit_date(reference, day, frequency, route)` from [`scripts/start_dates.py`](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/scripts/start_dates.py) with the date the timetable cycle begins. Never hard-code a placeholder date.
* Use `HH:MM` times, spaced postcodes (`LL21 4ST`), 5-decimal coordinates, RFC 5545 `frequency` rules, and comma-separated `YYYY-MM-DD` `exceptions`.
* Add new councils to [`services.csv`](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/services.csv), [`datapackage.json`](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/datapackage.json), and [`geocache/authority_bboxes.json`](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/geocache/authority_bboxes.json).

## 2. Rebuild & check

Follow the [refresh and validation workflow](usage.md).

## 3. Submit

```bash
git checkout -b feature/update-<council_slug>
git commit -m "Update <council_slug> mobile library timetable"
```

Open a pull request with `python scripts/validate.py` passing with 0 errors.
