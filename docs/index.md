---
---

{% assign ref = site.github.build_revision | default: 'main' %}

# Mobile libraries data

An open dataset bringing together mobile library stops, schedules, estimated
road routes and service information from across the UK. It gives researchers
and public bodies a consistent starting point for understanding provision.

> **Use with care:** This is not an official census or a count of stops
> operating today. Data may be incomplete, expired or approximate. Read the
> [briefing](briefing.md) and [data limitations](accuracy-audit-checkpoint.md)
> before using it.

## What's in this data

The [briefing](briefing.md) gives the date and counts for the published
snapshot. The files have passed automated checks for their format and
consistency. Some routes are not shown while they need further checking;
their stops remain in the dataset.

## Download the data

Downloads below are tied to the same repository revision as this site.
Files are UTF-8 CSV or GeoJSON, unless otherwise stated.

| Dataset | Download | What it contains |
| --- | --- | --- |
| Stops and schedules | [CSV](https://raw.githubusercontent.com/LibrariesHacked/mobilelibraries-data/{{ ref }}/data/uk_mobile_library_stops.csv) · [GeoJSON](https://raw.githubusercontent.com/LibrariesHacked/mobilelibraries-data/{{ ref }}/data/uk_mobile_library_stops.geojson) | Combined published stop records. GeoJSON excludes stops without coordinates. |
| Road routes | [CSV](https://raw.githubusercontent.com/LibrariesHacked/mobilelibraries-data/{{ ref }}/data/uk_mobile_library_routes.csv) · [GeoJSON](https://raw.githubusercontent.com/LibrariesHacked/mobilelibraries-data/{{ ref }}/data/uk_mobile_library_routes.geojson) | Estimated journeys between stops, not records of where the vehicle went. |
| Routes left out | [CSV](https://raw.githubusercontent.com/LibrariesHacked/mobilelibraries-data/{{ ref }}/data/uk_mobile_library_route_omissions.csv) | Routes left out and why. |
| Location accuracy | [CSV](https://raw.githubusercontent.com/LibrariesHacked/mobilelibraries-data/{{ ref }}/data/uk_mobile_library_stops_accuracy.csv) | Where each location came from and how accurate we think it is. |
| Things to check | [CSV](https://raw.githubusercontent.com/LibrariesHacked/mobilelibraries-data/{{ ref }}/data/uk_mobile_library_plausibility.csv) | Possible problems that need checking; these are not confirmed errors. |
| Service registry | [CSV](https://raw.githubusercontent.com/LibrariesHacked/mobilelibraries-data/{{ ref }}/services.csv) | Authority service statuses and supporting information. |
| National summary | [JSON](https://raw.githubusercontent.com/LibrariesHacked/mobilelibraries-data/{{ ref }}/data/summary.json) | National figures and when they were produced. |
| Individual authorities | [Browse files](https://github.com/LibrariesHacked/mobilelibraries-data/tree/{{ ref }}/data) | Per-authority stop files and supporting datasets. |
| Schema and package | [Schema](https://raw.githubusercontent.com/LibrariesHacked/mobilelibraries-data/{{ ref }}/schemas/mobile-library-stops.json) · [Data package](https://raw.githubusercontent.com/LibrariesHacked/mobilelibraries-data/{{ ref }}/datapackage.json) | Machine-readable schema and resource descriptions. |

## Understand and use the data

- [Fields and schedules](schema.md) explains the columns and how visit dates
  are worked out, including why the first visit date must come from council information.
- [Locations](geocoding.md) describes coordinate sources and their limitations.
- [Routes](routing.md) explains road estimates and omitted groups.
- [National briefing](briefing.md) and [service registry](services-registry.md)
  provide a view of coverage and the figures derived from this snapshot.
- [How we check the data](assurance.md) and [automated checks](validation.md)
  explain what has and has not been checked.
- [Reviewing a council's data](council-audit.md) explains the maintenance
  and source-review process.

Automated checks cannot confirm every visit or location. Check with the
council before travelling.

## Sources and reuse

Data is compiled from council publications and open geographic sources. Council
licences need to be checked individually. Postcode data includes Office for
National Statistics, Ordnance Survey and Royal Mail material. Road routes use
OpenStreetMap: © OpenStreetMap contributors,
[ODbL](https://www.openstreetmap.org/copyright). The licence obligations for
derived geographic files should be confirmed before reuse. The repository code
is [MIT licensed](https://github.com/LibrariesHacked/mobilelibraries-data/blob/{{ ref }}/LICENSE.md).

For source information and full attribution, see the
[repository README](https://github.com/LibrariesHacked/mobilelibraries-data/blob/{{ ref }}/README.md). To report an error or request
support, [open an issue](https://github.com/LibrariesHacked/mobilelibraries-data/issues).
