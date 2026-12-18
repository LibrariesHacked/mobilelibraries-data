# Mobile libraries data

An open dataset bringing together mobile library stops, schedules, estimated
road routes and service information from across the UK. It gives researchers
and public bodies a consistent starting point for understanding provision.

> **Work in progress, not yet verified by services.** Automated checks look
> for inconsistencies, but the figures and locations have not all been checked
> against council sources or confirmed by services. Some timetables have
> expired, some are for future periods and some locations are broad estimates.
> The stop-record count is not a count of stops operating today. See
> [what still needs checking](accuracy-audit-checkpoint.md) before using the data.

## What's in this data

The combined data was generated on **{{ snapshot_date }}** and contains
**{{ scheduled_stops }} scheduled stop records** from **{{ authority_count }}
authority datasets**, and **{{ route_legs }} estimated journeys between stops**.
The files have passed automated checks for their format and consistency.
**{{ route_omissions }} routes** are not shown while they need further checking;
their stops remain in the dataset.

## Download the data

Downloads below are tied to the same repository revision as this site.
Files are UTF-8 CSV or GeoJSON, unless otherwise stated.

| Dataset | Download | What it contains |
| --- | --- | --- |
| Stops and schedules | [CSV]({{ raw_base }}/data/uk_mobile_library_stops.csv) · [GeoJSON]({{ raw_base }}/data/uk_mobile_library_stops.geojson) | Combined published stop records. GeoJSON excludes stops without coordinates. |
| Road routes | [CSV]({{ raw_base }}/data/uk_mobile_library_routes.csv) · [GeoJSON]({{ raw_base }}/data/uk_mobile_library_routes.geojson) | Estimated journeys between stops, not records of where the vehicle went. |
| Routes left out | [CSV]({{ raw_base }}/data/uk_mobile_library_route_omissions.csv) | Routes left out and why. |
| Location accuracy | [CSV]({{ raw_base }}/data/uk_mobile_library_stops_accuracy.csv) | Where each location came from and how accurate we think it is. |
| Things to check | [CSV]({{ raw_base }}/data/uk_mobile_library_plausibility.csv) | Possible problems that need checking; these are not confirmed errors. |
| Service registry | [CSV]({{ raw_base }}/services.csv) | Authority service statuses and supporting information. |
| National summary | [JSON]({{ raw_base }}/data/summary.json) | National figures and when they were produced. |
| Individual authorities | [Browse files]({{ repo_tree }}/data) | Per-authority stop files and supporting datasets. |
| Schema and package | [Schema]({{ raw_base }}/schemas/mobile-library-stops.json) · [Data package]({{ raw_base }}/datapackage.json) | Machine-readable schema and resource descriptions. |

## Understand and use the data

- [Fields and schedules](schema.md) explains the columns and how visit dates
  are worked out, including why the first visit date must come from council information.
- [Locations](geocoding.md) describes coordinate sources and their limitations.
- [Routes](routing.md) explains road estimates and omitted groups.
- [National briefing](briefing.md) and [service registry](services-registry.md)
  provide a view of coverage and the figures derived from this snapshot.
- [How we check the data](assurance.md) and [automated checks](validation.md)
  explain what has and has not been checked.
- [Council audit](council-audit.md) lists progress and the steps for reviewing
  each council.

Our automated checks look for problems such as missing fields and inconsistent
dates. They cannot confirm every visit or location. Location labels and
distances are estimates, and timetables can change between updates. Check with
the council before travelling.

The Fife and Scottish Borders records use their published 2027 timetables;
they do not include the remaining visits in December 2026.

## Sources and reuse

Data is compiled from council publications and open geographic sources. Council
licences need to be checked individually. Postcode data includes Office for
National Statistics, Ordnance Survey and Royal Mail material. Road routes use
OpenStreetMap: © OpenStreetMap contributors,
[ODbL](https://www.openstreetmap.org/copyright). The licence obligations for
derived geographic files should be confirmed before reuse. The repository code
is [MIT licensed]({{ repo_blob }}/LICENSE.md).

For source information and full attribution, see the
[repository README]({{ repo_blob }}/README.md). To report an error or request
support, [open an issue](https://github.com/LibrariesHacked/mobilelibraries-data/issues).
