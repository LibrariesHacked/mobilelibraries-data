# Mobile libraries data

[![Validate mobile library datasets](https://github.com/librarieshacked/mobilelibraries-data/actions/workflows/monitor.yml/badge.svg)](https://github.com/librarieshacked/mobilelibraries-data/actions/workflows/monitor.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

Open data on UK mobile library stops, timetables, driving routes, location accuracy, and council service status across all 210 active UK library authorities (plus 6 abolished historic councils). Part of [Libraries Hacked](https://www.librarieshacked.org); background at [Mobile Library Data Project](https://blog.librarydata.uk/mobile-library-data-project).

> **Audit checkpoint:** The December 2026 reconciliation is incomplete. Some council files and routes disagree, and national outputs have not been rebuilt from the latest council files. See the [audit handoff](docs/accuracy-audit-checkpoint.md) before relying on or publishing this version.

## National summary

* **Council coverage (210 active authorities):** **59 active services** (**54** `Active Verified` with public timetables, **4** `Active (No Public Timetable)`, **1** `Active - On Demand`), **48** `Discontinued` (with closure years), **103** `No Mobile (Urban/Home Delivery)`.
* **Stops & routes (54 `Active Verified` services):** **8,314 distinct stop locations** (**8,503 scheduled stops on routes**), **1,306 routes**, **108 vehicles**.
* **Road network:** **43,389.0 km (26,960.7 miles)** across **7,156 road legs** (**908.2 driving hours**; avg **6.06 km / 7.6 min** per leg). **66 legs over 50 km (5,441.3 km)** usually mean a mis-located stop and are flagged in `data/uk_mobile_library_plausibility.csv`.
* **Location accuracy:** **40.8%** high confidence (33.8% exact, traced to council map data or manually verified; 7.0% named place), **37.9%** moderate (postcode centre, median `62 m` radius), **20.8%** low (10.7% street estimate, 10.1% village/town centre or shared fallback point), **0.6%** not located (home visits and stops awaiting geocoding).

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

* **`data/uk_mobile_library_stops.csv`** / **`.geojson`**: All 8,503 scheduled stops across 8,314 distinct locations (19 columns).
* **`data/uk_mobile_library_routes.csv`** / **`.geojson`**: 7,156 road legs and 1,206 route lines.
* **`data/uk_mobile_library_stops_accuracy.csv`**: Location accuracy tier, source, and error radius per stop.
* **`data/summary.json`**: National and per-council totals, coverage, and accuracy stats.
* **`data/<council>.csv`**: Individual council stop tables (54 active services).
* **`services.csv`**: Master list of all 216 UK library authorities, statuses, closure dates, and confidence.

## Quick start

```bash
git clone https://github.com/librarieshacked/mobilelibraries-data.git
cd mobilelibraries-data
pip install -r requirements.txt

python scripts/validate.py       # Check schemas, precision, dates, and routes
python scripts/combine.py        # Rebuild combined stops, routes, accuracy, and summary.json
python scripts/routing.py --all  # Recalculate driving routes
python scripts/<council>.py      # Refresh one council
```

## Documentation

* **[UK mobile libraries data briefing](docs/briefing.md)** — Nation totals, closure timeline, accuracy summary, and data limits.
* **[Data quality, assurance, and AI provenance](docs/assurance.md)** — AI audit trail, plausibility checks, margin of error, and annual FOI tracking.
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
