---
layout: page
---

{% assign ref = site.github.build_revision | default: 'main' %}

# Mobile libraries data

Open data on UK mobile library stops, schedules, estimated road routes and services.

> **Use with care:** This is not an official census but is as good a count and aggregation of UK mobile library data that has been done. Data may be incomplete or expired or approximate. Read the [briefing](briefing.md) and check with the service if using for critical purposes.

## Download the data

Downloads below are tied to the same repository revision as this site. Files are UTF-8 CSV or GeoJSON, unless otherwise stated.

| Dataset                | Download                                                                                                                                                                                                                                                      | What it contains                                                             |
| ---------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------- |
| Stops and schedules    | [CSV](https://raw.githubusercontent.com/LibrariesHacked/mobilelibraries-data/{{ ref }}/data/uk_mobile_library_stops.csv) · [GeoJSON](https://raw.githubusercontent.com/LibrariesHacked/mobilelibraries-data/{{ ref }}/data/uk_mobile_library_stops.geojson)   | Combined published stop records. GeoJSON excludes stops without coordinates. |
| Road routes            | [CSV](https://raw.githubusercontent.com/LibrariesHacked/mobilelibraries-data/{{ ref }}/data/uk_mobile_library_routes.csv) · [GeoJSON](https://raw.githubusercontent.com/LibrariesHacked/mobilelibraries-data/{{ ref }}/data/uk_mobile_library_routes.geojson) | Estimated journeys between stops, not records of where the vehicle went.     |
| Routes left out        | [CSV](https://raw.githubusercontent.com/LibrariesHacked/mobilelibraries-data/{{ ref }}/data/uk_mobile_library_route_omissions.csv)                                                                                                                            | Routes left out and why.                                                     |
| Location accuracy      | [CSV](https://raw.githubusercontent.com/LibrariesHacked/mobilelibraries-data/{{ ref }}/data/uk_mobile_library_stops_accuracy.csv)                                                                                                                             | Where each location came from and how accurate we think it is.               |
| Things to check        | [CSV](https://raw.githubusercontent.com/LibrariesHacked/mobilelibraries-data/{{ ref }}/data/uk_mobile_library_plausibility.csv)                                                                                                                               | Possible problems that need checking; these are not confirmed errors.        |
| Service registry       | [CSV](https://raw.githubusercontent.com/LibrariesHacked/mobilelibraries-data/{{ ref }}/services.csv)                                                                                                                                                          | Authority service statuses and supporting information.                       |
| National summary       | [JSON](https://raw.githubusercontent.com/LibrariesHacked/mobilelibraries-data/{{ ref }}/data/summary.json)                                                                                                                                                    | National figures and when they were produced.                                |
| Individual authorities | [Browse files](https://github.com/LibrariesHacked/mobilelibraries-data/tree/{{ ref }}/data)                                                                                                                                                                   | Per-authority stop files and supporting datasets.                            |
| Schema and package     | [Schema](https://raw.githubusercontent.com/LibrariesHacked/mobilelibraries-data/{{ ref }}/schemas/mobile-library-stops.json) · [Data package](https://raw.githubusercontent.com/LibrariesHacked/mobilelibraries-data/{{ ref }}/datapackage.json)              | Machine-readable schema and resource descriptions.                           |

## Understand and use the data

- [Fields and schedules](schema.md) explains the columns and visit dates.
- [Locations](geocoding.md) describes coordinate sources and their limitations.
- [Routes](routing.md) explains road estimates and omitted groups.
- [National briefing](briefing.md) and [service registry](services-registry.md) provide a view of coverage and the figures derived from this snapshot.
- [How we check the data](assurance.md) and [automated checks](validation.md) explain what has and has not been checked.
- [Reviewing a council's data](council-audit.md) explains the maintenance and source-review process.

## Sources and reuse

Data comes from council publications and open geographic sources. Check individual council licences and the [source and attribution notices](https://github.com/LibrariesHacked/mobilelibraries-data/blob/{{ ref }}/README.md#acknowledgments) before reuse.

To report an error or request support, [open an issue](https://github.com/LibrariesHacked mobilelibraries-data/issues).
