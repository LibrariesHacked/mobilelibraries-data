# Mobile libraries data

[![Validate mobile library datasets](https://github.com/librarieshacked/mobilelibraries-data/actions/workflows/monitor.yml/badge.svg)](https://github.com/librarieshacked/mobilelibraries-data/actions/workflows/monitor.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

Open data on UK mobile library stops, timetables, driving routes, location accuracy, and council service status across all 210 active UK library authorities (plus 6 abolished historic councils). Part of [Libraries Hacked](https://www.librarieshacked.org); background at [Mobile Library Data Project](https://blog.librarydata.uk/mobile-library-data-project).

## National summary

* **Council coverage (210 active authorities):** **59 active services** (**54** `Active Verified` with public timetables, **4** `Active (No Public Timetable)`, **1** `Active - On Demand`), **48** `Discontinued` (with closure years), **103** `No Mobile (Urban/Home Delivery)`.
* **Stops & routes (54 `Active Verified` services):** **8,275 distinct stop locations** (**8,463 scheduled stops on routes**), **1,298 routes**, **109 vehicles**.
* **Road network:** **45,614.5 km (28,343.5 miles)** across **7,165 road legs** (**939.5 driving hours**; avg **6.37 km / 7.9 min** per leg).
* **Location accuracy:** **42.3%** high confidence (35.4% exact/council map, 7.0% named place), **40.5%** moderate (postcode centre, median `60 m` radius), **17.2%** low (10.0% street estimate, 7.2% village/town centre).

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

* **`data/uk_mobile_library_stops.csv`** / **`.geojson`**: All 8,463 scheduled stops across 8,275 distinct locations (19 columns).
* **`data/uk_mobile_library_routes.csv`** / **`.geojson`**: 7,165 road legs and 1,203 route lines.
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
