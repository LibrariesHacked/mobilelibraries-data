# Mobile libraries data

[![Validate mobile library datasets](https://github.com/librarieshacked/mobilelibraries-data/actions/workflows/monitor.yml/badge.svg)](https://github.com/librarieshacked/mobilelibraries-data/actions/workflows/monitor.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

Open data on UK mobile library stops, timetables, estimated routes and services.

> **Use with care:** Data may be incomplete, expired or approximate. Check with the service and read the [briefing](docs/briefing.md).

## Getting Started

Download the data and read the guides at [data.mobilelibraries.org](https://data.mobilelibraries.org/). The [briefing](docs/briefing.md) summarises the published snapshot.

### Prerequisites

Python 3.10 or later.

### Installing

```bash
git clone https://github.com/LibrariesHacked/mobilelibraries-data.git
cd mobilelibraries-data
pip install -r requirements.txt
```

See [how to run the scripts](docs/usage.md) for refreshing and combining data.

## Running the tests

```bash
PYTHONPATH=scripts python -m unittest discover -s tests
python scripts/validate.py
```

The tests and validation check the scripts and data format. They cannot prove that every stop or timetable is correct.

## Built With

- [Python](https://www.python.org/) and [Frictionless](https://framework.frictionlessdata.io/)
- [Postcodes.io](https://postcodes.io/) and [OpenStreetMap](https://www.openstreetmap.org/)
- [OSRM](https://project-osrm.org/) and [OpenRouteService](https://openrouteservice.org/)

## Contributing

See [how to contribute](docs/contributing.md) and [how we check the data](docs/assurance.md).

## Authors

[Libraries Hacked](https://www.librarieshacked.org) and the project's [contributors](https://github.com/LibrariesHacked/mobilelibraries-data/graphs/contributors).

## License

The code is available under the [MIT License](LICENSE.md). Council data is adapted under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/) where the council publishes it under that licence.

## Acknowledgments

The data uses council publications and open geographic sources. Reuse must keep the following notices:

- **Council timetables and maps:** adapted from each council's publications. See the `timetable` column for sources.
- **Postcodes and postcode centres:** from [Postcodes.io](https://postcodes.io), which serves the ONS Postcode Directory, OS Open Names and the Scottish Postcode Directory. Source: Office for National Statistics licensed under the Open Government Licence v3.0. Contains OS data © Crown copyright and database right. Contains Royal Mail data © Royal Mail copyright and database right. Contains National Statistics data © Crown copyright and database right.
- **OpenStreetMap:** some stop coordinates and estimated road routes use OpenStreetMap data. © OpenStreetMap contributors, available under the [Open Database Licence](https://www.openstreetmap.org/copyright).
- **Other open location records:** selected records from the [Food Standards Agency](https://ratings.food.gov.uk/), the Department for Transport's [NaPTAN](https://www.gov.uk/government/collections/national-public-transport-access-node-schema) and [NatureScot](https://www.nature.scot/) use the Open Government Licence v3.0. NatureScot office locations credit © SNH (NatureScot).
- **Geograph location references:** source credits and [CC BY-SA 2.0](https://creativecommons.org/licenses/by-sa/2.0/) terms are recorded in the [location review evidence](geocache/location_reviews/2026-12-21_follow_up_searches.json). No photographs are reproduced.
