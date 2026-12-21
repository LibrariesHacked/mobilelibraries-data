---
layout: page
---

{% assign ref = site.github.build_revision | default: 'main' %}

# Mobile libraries data

Open data on UK mobile library stops, schedules, estimated road routes and services.

> **Use with care:** This is not an official census but is as good a compilation of UK mobile library data as has been done. Data may be incomplete, expired or approximate. The [briefing](briefing.md) explains its limits; the service is the source for current information.

## Download the data

Downloads below are tied to the same repository revision as this site. Files are CSV or GeoJSON, unless otherwise stated.

| Dataset                | Download                                                                                                                                                                                                                                                      | What it contains                                                             |
| ---------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------- |
| Stops and schedules    | [CSV](https://raw.githubusercontent.com/LibrariesHacked/mobilelibraries-data/{{ ref }}/data/uk_mobile_library_stops.csv) · [GeoJSON](https://raw.githubusercontent.com/LibrariesHacked/mobilelibraries-data/{{ ref }}/data/uk_mobile_library_stops.geojson)   | Combined published stop records. GeoJSON excludes stops without coordinates. |
| Road routes            | [CSV](https://raw.githubusercontent.com/LibrariesHacked/mobilelibraries-data/{{ ref }}/data/uk_mobile_library_routes.csv) · [GeoJSON](https://raw.githubusercontent.com/LibrariesHacked/mobilelibraries-data/{{ ref }}/data/uk_mobile_library_routes.geojson) | Estimated journeys between stops, not actual vehicle tracking.               |
| Routes left out        | [CSV](https://raw.githubusercontent.com/LibrariesHacked/mobilelibraries-data/{{ ref }}/data/uk_mobile_library_route_omissions.csv)                                                                                                                            | Routes left out and why.                                                     |
| Location accuracy      | [CSV](https://raw.githubusercontent.com/LibrariesHacked/mobilelibraries-data/{{ ref }}/data/uk_mobile_library_stops_accuracy.csv)                                                                                                                             | Sources for each location came from and how accurate we think it is.               |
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

Data comes from council publications and open geographic sources. Reuse is subject to individual council licences and the [source and attribution notices](https://github.com/LibrariesHacked/mobilelibraries-data/blob/{{ ref }}/README.md#acknowledgments).

To report an error or request support, [open an issue](https://github.com/LibrariesHacked mobilelibraries-data/issues).
