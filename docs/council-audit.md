# Council-by-council audit

This list covers the 54 services with published stop datasets. It is a work
list, not a claim that the locations have all been checked. Five services
recorded as active have no stop dataset; their status and available stop
information still need checking in [`services.csv`](../services.csv).

## How to review a council

1. Record the date and link to the current council timetable and map. Keep an
   archive where permitted. Check whether the service and its stop list are current.
   Account for every listing page, route, PDF and table, including pagination,
   continuation rows and advertised feature counts. Investigate differences
   rather than treating a smaller extraction as a confirmed reduction.
2. Compare every stop, its day, times, vehicle, route and frequency with the
   source. Check that `start` is a real visit in the correct cycle and record
   published cancellations or moved visits. Do not invent dates.
3. Check locations against the council source first. Where it has no location,
   use a suitable open source for the named place, street, postcode or community.
   Record the source and keep the accuracy estimate appropriate to the evidence.
   Do not guess if the place cannot be identified. Treat private house calls
   carefully and do not infer an exact address.
4. Review the council's entries in the [location accuracy file](../data/uk_mobile_library_stops_accuracy.csv),
   [plausibility report](../data/uk_mobile_library_plausibility.csv) and
   [omitted routes](../data/uk_mobile_library_route_omissions.csv). Check
   unusual journeys, conflicting postcodes and missing locations against the
   source. A flag is a prompt to investigate, not proof of an error.
5. Correct the council script and data where evidence supports a change.
   Use a [reviewed override](geocoding.md#fixing-stop-locations) only when
   someone has checked that specific stop and recorded the evidence.
   Rebuild its routes and the national files, then run [validation](validation.md).
6. Update the row below with the review date, reviewer, evidence and any
   unresolved issues. Mark it **Reviewed** only when the timetable and every
   location have been checked. Record remaining uncertainty rather than
   treating an automated grade as a completed review. Repeat when the source
   changes, and periodically check for updated timetables.

An **Earlier schedule review** covered schedule fields, not every location.
A **Working report** is an unverified review that needs checking against its
sources. **To review** means no complete review is recorded here; it does not
mean that no previous work was done.

Stop records are not necessarily unique stops: one stop can have multiple
routes or date ranges. Check identities and counting rules against the source
before reporting provision; neither a row count nor matching names alone prove
a count. Record services with missing stop information as unknown, not zero.

On 18 December 2026, an Angus timetable check corrected route labels and
published cancellations. Its holiday alternatives and locations still need
review, so it remains **To review**. A targeted Perth and Kinross check found
that some 2026 stops move to different 2027 routes; it is not a full review.
See the [checkpoint](accuracy-audit-checkpoint.md) for details.

## Progress

| Council | Progress |
| :--- | :--- |
| Bath and North East Somerset | To review |
| Bedford | To review |
| Birmingham | Earlier schedule review |
| Cambridgeshire | To review |
| Cheshire East | Working report |
| Cheshire West and Chester | Earlier schedule review |
| Cornwall | Working report |
| County Durham | Working report |
| Derbyshire | To review |
| East Riding of Yorkshire | Earlier schedule review |
| Essex | Working report |
| Hillingdon | Earlier schedule review |
| Kent | Working report |
| Lancashire | To review |
| Leicester | Earlier schedule review |
| Leicestershire | To review |
| Lincolnshire | Working report |
| Norfolk | Working report |
| North Lincolnshire | To review |
| North Somerset | Earlier schedule review |
| North Yorkshire | Earlier schedule review |
| Northumberland | Working report |
| Nottinghamshire | Working report |
| Peterborough | Earlier schedule review |
| Portsmouth | Earlier schedule review |
| Shropshire | To review |
| Somerset | Working report |
| Staffordshire | Earlier schedule review |
| Stockton-on-Tees | To review |
| Suffolk | Earlier schedule review |
| Walsall | To review |
| Warwickshire | To review |
| Wiltshire | Earlier schedule review |
| Worcestershire | Earlier schedule review |
| York | Earlier schedule review |
| LibrariesNI | Working report |
| Angus | To review |
| City of Edinburgh | Earlier schedule review |
| East Ayrshire | To review |
| Eilean Siar | Approximate area schedules only; individual stops, locations and hours are not published |
| Fife | To review |
| Highland | 2026 sources refreshed; Dingwall stops not published, some hours assumed and Skye dates inferred. Coordinate sources need review |
| Midlothian | Earlier schedule review |
| Orkney Islands | To review |
| Perth and Kinross | To review |
| Shetland Islands | Earlier schedule review |
| South Ayrshire | To review |
| Stirling | To review |
| The Scottish Borders | To review |
| West Dunbartonshire | Earlier schedule review |
| Carmarthenshire | To review |
| Conwy | Earlier schedule review |
| Flintshire | 18 Connects-supported stops from the council's three-week rota; school visits are omitted and complete coverage remains unknown |
| Neath Port Talbot | Earlier schedule review |
| Pembrokeshire | Working report |

The [working reports](audit-reports/2026-12-17/) and
[audit checkpoint](accuracy-audit-checkpoint.md) contain the current notes and
known unresolved issues.
