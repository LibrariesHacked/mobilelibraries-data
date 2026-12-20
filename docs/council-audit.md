---
---

# Reviewing a council's data

Review published services periodically and when their source information
changes. Use [`services.csv`](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/services.csv) to identify services and their
sources. A service without a public stop list is a gap in the data; this does
not mean it has no stops.

## Review checklist

1. Check the service's current timetable, map and service status. Record source
   links and the date checked, and keep copies of source files where permitted.
   Check every page, route and table, and compare the number of stops found
   with any total given by the service.
2. Compare stop names, days, times, vehicles, routes and frequencies with the
   source. `start` must be a real visit in the correct cycle. Record published
   exceptions and moved visits; do not invent dates.
3. Check locations against council data for the same stop first. Otherwise use
   a documented open source or leave the location blank. Record the source
   and how precise it is. Do not guess the locations of private house calls.
4. Review the [accuracy file](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/data/uk_mobile_library_stops_accuracy.csv),
   [possible problems](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/data/uk_mobile_library_plausibility.csv) and
   [routes left out](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/data/uk_mobile_library_route_omissions.csv). A flag
   means something needs checking; it does not prove there is an error.
5. Correct the script and data only where the source supports it. Keep older
   stop data and record unmatched names without assuming a stop has closed.
   Describe conflicting information, missing stops and any assumptions in the
   dated source reports and service notes.
6. Reapply reviewed location corrections, rebuild affected routes and national outputs,
   and run the [validation workflow](usage.md#2-rebuild-routes-and-check-the-data).
   Review failures and retain the previous dataset if a refresh fails.
7. Record the review date, source and remaining uncertainty in
   [`services.csv`](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/services.csv) and the source reports. Do not
   describe a timetable-only check or automated pass as a complete review.

The [data limitations](accuracy-audit-checkpoint.md) explain what the
published data can and cannot establish. See
[how we check the data](assurance.md) for automated checks and requesting
information from services.
