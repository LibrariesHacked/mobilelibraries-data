# Mobile libraries data

[![Validate mobile library datasets](https://github.com/librarieshacked/mobilelibraries-data/actions/workflows/monitor.yml/badge.svg)](https://github.com/librarieshacked/mobilelibraries-data/actions/workflows/monitor.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

Open data on UK mobile library stops, timetables, driving routes, location accuracy, and council service status across all 210 active UK library authorities (plus 6 abolished historic councils). Part of [Libraries Hacked](https://www.librarieshacked.org); background at [Mobile Library Data Project](https://blog.librarydata.uk/mobile-library-data-project).

> **Use with care:** This is an independently compiled, incomplete dataset, not an official census or a definitive list of stops operating today. Read the limitations below and the [audit checkpoint](docs/accuracy-audit-checkpoint.md) before using it.

## National summary

See [the generated briefing](docs/briefing.md) and [`data/summary.json`](data/summary.json) for the latest snapshot. Counts and accuracy tiers are derived from the dataset, not independent verification. Route totals omit groups that need review, and estimated road routes are not observed vehicle paths.

## What this snapshot tells you

The 19 December 2026 refresh brings together council and library-service
timetables, maps and other open geographic data. It contains **8,581 schedule
records** for 55 services; these are not 8,581 distinct stops or a count of
current provision. Eilean Siar contributes 24 schedules for broad service
areas rather than individual stops. Source pages and timetables are archived
under [`raw/`](raw/); superseded stop datasets are retained historically.
Some archived web pages have embedded credentials redacted.

Council-specific scripts extract stops and dated visit patterns. Council
coordinates and documented open-data locations are used where available;
uncertain locations remain unlocated or flagged for review. Road routes are
estimates calculated from OpenStreetMap roads, not observed journeys. Automated
checks test file structure, dates and route consistency; they cannot establish
that a source is complete or that a stop is actually operating.

### Main limitations

* Four active services have no stop dataset: Ceredigion, Isle of Anglesey,
  Sandwell and Wakefield. Missing data does not mean no service.
* Flintshire omits unlisted school visits; Highland omits Dingwall stops not
  published by the operator. Highland uses some assumed hours and inferred
  dates. Eilean Siar's hours and split-day order are assumed.
* **577 records have expired end dates**, and **4,543 have no end date** to
  check. In particular, many Highland and Eilean Siar schedules end in 2026.
* **492 records have no coordinates** and **462 more** have coordinates
  awaiting source review. GeoJSON omits records without coordinates.
* **326 route groups are omitted** where routing or stop data needs review.
  Published routes are estimates; discrepancies may reflect the road model,
  the timetable or the stop locations.

The [briefing](docs/briefing.md) explains the national picture, while the
[audit checkpoint](docs/accuracy-audit-checkpoint.md) records detailed findings
and remaining release steps. Figures above are a snapshot, not live counts.

## How the data is built

```mermaid
flowchart LR
    A["Council pages, PDFs & maps"] --> B["Council scripts (scripts/*.py)"]
    B --> C["Per-council stops (data/*.csv)"]
    C --> D["Route builder (scripts/routing.py)"]
    C --> E["Combine & accuracy (scripts/combine.py)"]
    D --> E
    E --> F["Combined stops, routes, accuracy & summary.json"]
    F --> G["Automated checks (scripts/validate.py)"]
```

## Published files

* **`data/uk_mobile_library_stops.csv`** / **`.geojson`**: Combined scheduled stops; GeoJSON excludes stops without coordinates.
* **`data/uk_mobile_library_routes.csv`** / **`.geojson`**: Estimated road legs and route lines.
* **`data/uk_mobile_library_route_omissions.csv`**: Route groups omitted and reasons.
* **`data/uk_mobile_library_stops_accuracy.csv`**: Location accuracy tier, source, and error radius per stop.
* **`data/summary.json`**: National and per-council totals, coverage, and accuracy stats.
* **`data/<council>.csv`**: Individual council stop or area tables (55 services).
* **`services.csv`**: Master list of all 216 UK library authorities, statuses, closure dates, and confidence.

## Quick start

```bash
git clone https://github.com/librarieshacked/mobilelibraries-data.git
cd mobilelibraries-data
pip install -r requirements.txt

python scripts/<council>.py      # Refresh one council
python scripts/manual_geocode.py --apply-overrides
python scripts/routing.py --authority <council_slug> --engine osrm --osrm-url http://127.0.0.1:5099/route/v1/driving
python scripts/combine.py        # Rebuild national data, checks, and briefing
python scripts/validate.py       # Check schemas, precision, dates, and routes
```

The route command expects [local OSRM](docs/routing.md#using-local-osrm).
## Documentation

The Cayman documentation site is configured for [data.mobilelibraries.org](https://data.mobilelibraries.org/). It builds on pushes to `main` and can also be deployed manually through the **Build and deploy documentation** workflow after GitHub Pages and DNS are configured.

* **[UK mobile libraries data briefing](docs/briefing.md)** — Nation totals, closure timeline, accuracy summary, and data limits.
* **[Data quality, assurance, and AI provenance](docs/assurance.md)** — AI audit trail, plausibility checks, margin of error, and annual FOI tracking.
* **[Council audit checklist](docs/council-audit.md)** — Review steps and progress across published services.
* **[Data fields and visit schedules](docs/schema.md)** — 19 columns, unique key, repeat rules, exceptions.
* **[Location and map coordinates](docs/geocoding.md)** — 5 accuracy tiers, lookup order, manual fixes.
* **[Driving routes between stops](docs/routing.md)** — Council map lines, OSRM/ORS routing, outputs.
* **[UK library services list](docs/services-registry.md)** — All 216 council records, statuses, confidence.
* **[How to run the scripts](docs/usage.md)** — Refreshing councils, combining files, routing, fixing pins.
* **[Data checking and quality](docs/validation.md)** — Automated checks, Frictionless checks, CI.
* **[How to contribute](docs/contributing.md)** — Adding council scripts, raw archiving, pull requests.

## License & tools

* **Code:** [MIT License](LICENSE.md). **Data:** Adapted from council publications under [OGL v3.0](http://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/) where applicable.
* **Tools:** Python 3.10+, Frictionless Data, Postcodes.io, OpenStreetMap/OSRM, OpenRouteService.

### Data sources and attribution

The data combines council publications with third-party geographic data. Reuse must keep these notices:

* **Council timetables and maps:** adapted from each council's own publications (see the `timetable` column); council data is reused under [OGL v3.0](http://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/) where the council publishes it under that licence.
* **Postcodes and postcode centres:** looked up through [Postcodes.io](https://postcodes.io), which serves the ONS Postcode Directory, OS Open Names and the Scottish Postcode Directory. Source: Office for National Statistics licensed under the Open Government Licence v3.0. Contains OS data © Crown copyright and database right. Contains Royal Mail data © Royal Mail copyright and database right. Contains National Statistics data © Crown copyright and database right.
* **OpenStreetMap:** stops graded `osm_poi` or `osm_street_approx` in `data/uk_mobile_library_stops_accuracy.csv` have coordinates found through OpenStreetMap (Nominatim), and the road routes in `data/routes/` and `data/uk_mobile_library_routes.*` are calculated on OpenStreetMap roads (OSRM). © OpenStreetMap contributors, available under the [Open Database Licence (ODbL)](https://www.openstreetmap.org/copyright). The ODbL may require derived databases that contain this data to be shared under the same licence, so the licence of those columns and files should be confirmed with legal advice before reuse in a government product.
