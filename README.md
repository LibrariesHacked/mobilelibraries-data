# Mobile libraries data

[![Validate mobile library datasets](https://github.com/librarieshacked/mobilelibraries-data/actions/workflows/monitor.yml/badge.svg)](https://github.com/librarieshacked/mobilelibraries-data/actions/workflows/monitor.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

Open data on UK mobile library stops, timetables, driving routes, location accuracy, and council service status across all 210 active UK library authorities (plus 6 abolished historic councils). Part of [Libraries Hacked](https://www.librarieshacked.org); background at [Mobile Library Data Project](https://blog.librarydata.uk/mobile-library-data-project).

> **Use with care:** This independently compiled dataset is incomplete, not
> an official census or a list of stops operating today. Schedules may be
> expired or approximate, locations may be uncertain, and routes are
> estimates. See the [briefing](docs/briefing.md) for the snapshot and the
> [data limitations](docs/accuracy-audit-checkpoint.md) for known gaps.

## What we do

Council-specific scripts extract published timetables and use council and
other open geographic data to locate stops. Source material is archived under
[`raw/`](raw/) and superseded datasets are retained historically; some web
page archives have embedded credentials redacted. Road routes are calculated
estimates, not observed journeys. Automated checks identify inconsistencies
but cannot prove that a source is complete or a stop is operating.

## Published files

* **`data/uk_mobile_library_stops.csv`** / **`.geojson`**: Combined scheduled stops; GeoJSON excludes stops without coordinates.
* **`data/uk_mobile_library_routes.csv`** / **`.geojson`**: Estimated road legs and route lines.
* **`data/uk_mobile_library_route_omissions.csv`**: Route groups omitted and reasons.
* **`data/uk_mobile_library_stops_accuracy.csv`**: Location accuracy tier, source, and error radius per stop.
* **`data/summary.json`**: National and per-council totals, coverage, and accuracy stats.
* **`data/<council>.csv`**: Individual council stop or area tables.
* **`services.csv`**: Library authority statuses, closure dates, and confidence.

## Quick start

See [how to run the scripts](docs/usage.md) for installation, refresh and
validation commands.

## Documentation

The Cayman documentation site is configured for [data.mobilelibraries.org](https://data.mobilelibraries.org/). It builds on pushes to `main` and can also be deployed manually through the **Build and deploy documentation** workflow after GitHub Pages and DNS are configured.

* **[UK mobile libraries data briefing](docs/briefing.md)** — Nation totals, closure timeline, accuracy summary, and data limits.
* **[How we check the data](docs/assurance.md)** — Sources, plausibility checks and requesting information.
* **[Reviewing a council's data](docs/council-audit.md)** — Steps for regularly reviewing services and maintaining the data.
* **[Data limitations](docs/accuracy-audit-checkpoint.md)** — Coverage, schedule, location and routing caveats.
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
