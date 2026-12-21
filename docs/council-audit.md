---
layout: page
---

# Reviewing a council's data

The review process is intended for periodic checks and for changes to service sources. [`services.csv`](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/services.csv) identifies services and their sources.

## Review process

The review process is intended to cover the service's timetable, map and status, including all pages, routes and tables. It records source links and the date checked, retains source files where permitted, and compares stop counts with any total given by the service.

Stop names, days, times, vehicles, routes and frequencies are compared with the source. The `start` date is intended to represent a visit in the correct cycle, although the cycle may be unverified when a source is undated. Published exceptions and moved visits are recorded without inventing dates.

Location review starts with council data for the same stop. Other locations use a documented open source or remain blank. The source and its precision are recorded, and private house-call locations are not guessed.

Reviews include the [accuracy file](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/data/uk_mobile_library_stops_accuracy.csv), [possible problems](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/data/uk_mobile_library_plausibility.csv) and [routes left out](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/data/uk_mobile_library_route_omissions.csv). A flag means something may need checking; it does not prove there is an error.

Changes to scripts and data rely on source evidence. Older stop data is retained, and an unmatched name does not by itself mean a stop has closed. Dated source reports and service notes describe conflicting information, missing stops and assumptions.

The [validation workflow](usage.md#2-rebuild-routes-and-check-the-data) reapplies reviewed location corrections, rebuilds affected routes and national outputs, and checks the results. Failures are reviewed and the previous dataset is retained if a refresh fails.

[`services.csv`](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/services.csv) and source reports record review dates, sources and remaining uncertainty. Refresh scripts retain outstanding notes, which are updated when source evidence resolves an issue. A timetable-only check or automated pass is not a complete review.

[How we check the data](assurance.md) describes automated checks and requests for information from services.
