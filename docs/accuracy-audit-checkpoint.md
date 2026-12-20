---
---

# Data limitations

This dataset brings information together from different sources. It is not an
official census or a complete list of stops operating today. The
[briefing](briefing.md) summarises the published snapshot. Check with the
service before travelling or making decisions about a particular stop.

## Coverage

Some active services have no published stop dataset. A missing dataset does not
mean that the service has no stops. Other datasets cover only the stops or
areas that could be established from available sources:

- **Angus:** some school-term and holiday changes are not fully represented.
- **Flintshire:** the dataset covers council-listed Connects-supported stops;
  school visits that are not listed are left out.
- **Highland:** Dingwall's published information describes areas rather than
  individual stops, so those stops are left out. Some hours are assumed as
  09:00–17:00, and some Skye dates are worked out from the week in the source.
- **Eilean Siar:** records describe broad service areas, not individual stops.
  Locations are unknown. Full-day hours are assumed as 09:00–17:00; split
  days use 09:00–13:00 and 13:00–17:00, with the upper calendar colour
  assumed to be the morning visit.
- **Essex:** some stops shown on the map are not in the linked timetables;
  whether they are still served needs checking.
- **Libraries NI:** the Fermanagh source contains different service notices.
  An interim Enniskillen stop is not included because its dates and hours
  need confirmation.

See [`services.csv`](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/services.csv) and the dated source material and issue
reports under [`raw/`](https://github.com/LibrariesHacked/mobilelibraries-data/tree/main/raw/) for service-specific evidence and caveats.

## Schedules

Records may describe past or future timetables, or timetables without an end
date. Some services only have their next published timetable. A blank end date
does not mean a schedule is current. Do not add visits after the dates
published by the service. Some sources leave out times or give conflicting
information; record assumptions and unresolved issues with the source.
Automated checks identify invalid dates and questionable time order, but
cannot prove that a repeating schedule matches a real visit.

## Locations and routes

Some stops have no map location, and the sources of some locations still need
checking. The accuracy grades and distances are only estimates. Routes are
estimates or based on published lines; they are not recorded vehicle journeys.
If we cannot produce a reliable route, we leave it out but keep its stops. See
the [location guide](geocoding.md), [routing guide](routing.md) and
[omission report](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/data/uk_mobile_library_route_omissions.csv).

## Historical data

Older stop datasets and source material are kept under `raw/` and
[`history/`](https://github.com/LibrariesHacked/mobilelibraries-data/tree/main/history/) where available. A missing name in a later source
does not by itself prove a stop closed: it may have been renamed or omitted.
