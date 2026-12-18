# Mobile libraries data

[![Validate mobile library datasets](https://github.com/librarieshacked/mobilelibraries-data/actions/workflows/monitor.yml/badge.svg)](https://github.com/librarieshacked/mobilelibraries-data/actions/workflows/monitor.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

Open data on UK mobile library stops, timetables, driving routes, location accuracy, and council service status across all 210 active UK library authorities (plus 6 abolished historic councils). Part of [Libraries Hacked](https://www.librarieshacked.org); background at [Mobile Library Data Project](https://blog.librarydata.uk/mobile-library-data-project).

> **Audit checkpoint:** The December 2026 reconciliation is incomplete. National files have been rebuilt, but timetable phases, locations, route omissions and service statuses still need source review. See the [audit handoff](docs/accuracy-audit-checkpoint.md) before relying on or publishing this version.

## National summary

See [the generated briefing](docs/briefing.md) and [`data/summary.json`](data/summary.json) for the latest snapshot. Counts and accuracy tiers are derived from the dataset, not independent verification. Route totals omit groups that need review, and estimated road routes are not observed vehicle paths.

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
* **`data/<council>.csv`**: Individual council stop tables (54 active services).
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
