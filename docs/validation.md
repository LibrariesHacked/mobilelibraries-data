# Data checking and quality

## 1. Automated check suite

After refreshing a council or changing its locations, rebuild its routes first,
then run the national build and validation:

```bash
python scripts/manual_geocode.py --apply-overrides
python scripts/routing.py --authority <council_slug> --engine osrm --osrm-url http://127.0.0.1:5099/route/v1/driving
python scripts/combine.py
python scripts/validate.py
```

The routing command expects a running local OSRM service; see
[routing setup](routing.md#using-local-osrm). Repeat it for each changed
council. The combine step rebuilds accuracy estimates and the plausibility
report, combines routes and omissions, and generates the briefing. It stops
if those steps or its schema check fail. The final validation runs the wider
checks below. Resolve errors and review the reported discrepancies before
publishing; automated checks do not replace the
[council-by-council audit](council-audit.md).

Checks the resources in [`datapackage.json`](../datapackage.json) and the authority stop files:

* **Table schema:** Checks column types, required fields, formats, and council links (`data/library-services.csv`).
* **Coordinates:** Requires 5 decimal places (`^-?\d+\.\d{5}$`) within UK/Ireland bounds.
* **Visit rules:** Checks `frequency` matches supported RFC 5545 RRULEs and that `start` falls on the stated weekday or monthly rule. This does not establish that the date or recurrence phase matches the council's real visits.
* **Exceptions:** Allows only empty values or comma-separated `YYYY-MM-DD` dates (no free text).
* **Times & dates:** Warns when `arrival > departure` so questionable source times can be retained and reviewed; rejects `start > end`. Reports stop records with an end date that has passed or is within 30 days. A blank `end` cannot be checked for expiry; one expired stop does not mean the whole service has ended.
* **Coverage:** Reports services marked active with a missing or empty stop dataset, and authorities whose service status has less than high confidence or lacks a source URL. These are review prompts, not confirmation of service status or stop-list completeness.
* **Clean text:** Rejects multi-line cells, unmatched brackets `(` / `)`, and broken characters (`â€™`, `â€“`, `Â`, `RichaRoad`, `UndeRoad`).
* **Route links and geometry:** Checks authority road legs against known routes and stops, validates their lines, and flags endpoints more than 1 km from their stops.

## 2. Direct Frictionless checks

```bash
python -m frictionless validate datapackage.json
python -m frictionless validate data/conwy.csv --schema schemas/mobile-library-stops.json
```

## 3. Continuous integration

[`.github/workflows/monitor.yml`](../.github/workflows/monitor.yml) runs these checks on relevant pushes, pull requests and weekly. Expiry and coverage warnings appear in the workflow run; they do not prove that a source is current or trigger a data refresh.
It runs the offline test suite and checks committed route coverage, stop order,
private gaps and timetable plausibility offline before rebuilding the national
outputs. It does not reroute against a live server or verify that an existing
road-routing omission would still occur with a different map extract. Rebuild
affected council routes locally after changing their stops or timetables.
