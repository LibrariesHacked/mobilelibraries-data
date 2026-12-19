# UK mobile libraries data briefing

Summary of UK mobile library provision, routes, location accuracy, and known data limits (December 2026 snapshot).

> **Work in progress:** These figures have not been verified by the services and are not an official census. Stop records mix timetable periods, including expired and future schedules, and Eilean Siar records represent broad areas rather than individual stops. Their count is not a count of stops operating today. The source of each coordinate is not yet consistently recorded; locations and derived routes are not source-assured. Automated checks do not establish factual accuracy. See the [omission report](../data/uk_mobile_library_route_omissions.csv) and [audit checkpoint](accuracy-audit-checkpoint.md) before using the figures.

> **Incomplete coverage:** Eilean Siar: Partial coverage: area visits are not individual stops. Locations are unknown; 09:00-17:00 hours and split-day order are assumed. Calendars end in 2026.; Highland: Partial coverage: Dingwall has no published stop list. Some hours are assumed 09:00-17:00 and conflicting Skye dates are inferred; see source issues. Schedules end at their last published 2026 dates.; Flintshire: Partial coverage: 18 Connects-supported stops; school visits omitted. Three-week cycle anchored to council-published resumption dates. National totals do not represent complete provision.

## Headline figures

* **Active services:** **59** of **210** UK library authorities run a mobile library (**55** with stop or area datasets, **4** active without stop datasets, **0** on-demand).
* **Closed & non-mobile authorities:** **48** have closed a mobile service since 2011; **103** run static branches and/or home delivery only.
* **Stops & fleet (55 published services):** **8,306** distinct stop locations (**8,581** scheduled route stops), **1,314** routes, and **107** vehicles (~**114** active vans UK-wide including the 4 non-public services).
* **Road travel:** **23,950.7 km (14,882.3 miles)** across **5,079** road legs (**528.7** driving hours; avg **4.72 km / 6.2 min** per leg).

## Breakdown by nation

| Nation | Authorities | Active (Published) | Active (Other) | Closed | No Mobile | Vans | Distinct stops | Route stops | Road km |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| England | 155 | 35 | 2 | 36 | 82 | 64 | 6,260 | 6,452 | 19,050.3 |
| Scotland | 32 | 14 | 0 | 8 | 10 | 25 | 1,529 | 1,596 | 3,572.1 |
| Wales | 22 | 5 | 2 | 4 | 11 | 5 | 217 | 229 | 421.4 |
| Northern Ireland | 1 | 1 | 0 | 0 | 0 | 13 | 300 | 304 | 906.7 |
| **UK total** | **210** | **55** | **4** | **48** | **103** | **107** | **8,306** | **8,581** | **23,950.7** |

## Service provision over time (2010–2026)

Across the **107** councils known to have run a mobile library since 2010 (`59` active + `48` closed), **44.9%** have ended their service:

```mermaid
xychart-beta
    title "Active UK mobile library services (known cohort of 107)"
    x-axis [2010, 2012, 2014, 2016, 2018, 2020, 2022, 2024, 2026]
    y-axis "Services operating" 40 --> 115
    line [107, 104, 101, 90, 83, 68, 68, 62, 59]
```

### By nation

| Nation | Authorities | 2010 | 2015 | 2020 | 2026 | Change (2010–2026) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| England | 155 | 73 | 61 | 42 | 37 | -49.3% (`-36`) |
| Scotland | 32 | 22 | 22 | 17 | 14 | -36.4% (`-8`) |
| Wales | 22 | 11 | 11 | 8 | 7 | -36.4% (`-4`) |
| Northern Ireland | 1 | 1 | 1 | 1 | 1 | 0.0% (`0`) |
| **UK total** | **210** | **107** | **95** | **68** | **59** | **-44.9% (`-48`)** |

### By English region

| Region | Authorities | 2010 | 2015 | 2020 | 2026 | Change (2010–2026) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| East Midlands | 10 | 8 | 8 | 5 | 5 | -37.5% (`-3`) |
| East of England | 11 | 9 | 6 | 6 | 6 | -33.3% (`-3`) |
| London | 33 | 2 | 2 | 2 | 1 | -50.0% (`-1`) |
| North East | 12 | 5 | 5 | 5 | 3 | -40.0% (`-2`) |
| North West | 24 | 8 | 6 | 3 | 3 | -62.5% (`-5`) |
| South East | 19 | 12 | 10 | 3 | 2 | -83.3% (`-10`) |
| South West | 17 | 12 | 8 | 6 | 5 | -58.3% (`-7`) |
| West Midlands | 14 | 9 | 9 | 7 | 7 | -22.2% (`-2`) |
| Yorkshire and The Humber | 15 | 8 | 7 | 5 | 5 | -37.5% (`-3`) |

### Largest active services

| Authority | Distinct stops | Route stops | Vans | Road km |
| :--- | :--- | :--- | :--- | :--- |
| Norfolk | 937 | 939 | 3 | 2,136.8 |
| Highland | 524 | 543 | 6 | 1,454.9 |
| Suffolk | 487 | 487 | 3 | 1,093.2 |
| Nottinghamshire | 408 | 408 | 3 | 370.0 |
| Lancashire | 402 | 402 | 4 | 875.2 |
| Cambridgeshire | 379 | 387 | 1 | 1,240.5 |
| Wiltshire | 307 | 360 | 3 | 1,743.8 |
| LibrariesNI | 300 | 304 | 13 | 906.7 |

## Coordinate sources

This is an **incomplete provenance audit**, not a final source breakdown. Counts are stop records, not distinct places. A recorded source is not proof of an exact stopping position. Records pending source documentation still need refreshing or removal of their coordinates.

| Recorded method | Stop records |
| :--- | ---: |
| Council map | 3,009 |
| No coordinate | 492 |
| OpenStreetMap | 1,274 |
| Other recorded source (community_reference) | 1 |
| Other recorded source (place_api) | 2,152 |
| Postcode lookup | 1,191 |
| Source documentation pending | 462 |

## Location accuracy

Every stop has an estimated location grade in [`data/uk_mobile_library_stops_accuracy.csv`](../data/uk_mobile_library_stops_accuracy.csv). These grades do not establish coordinate provenance, are not a completed stop-by-stop audit, and the distances are not guaranteed limits. Coordinates without documented sources must be refreshed or removed while retaining the stop:

* **Higher-detail locations (`35.4%`, `3,035` stop records):** **3,000** council map coordinates or reviewed overrides (`5–10 m`) and **35** mapped landmarks (`35 m`). A map coordinate still needs to be checked against the stop.
* **Postcode-labelled (`13.9%`, `1,191` records):** Estimated distance `25–1,500 m`, median `58 m`. The label alone does not prove the coordinate was derived from a postcode.
* **Low confidence (`45.0%`, `3,863` stops):** **1,136** street estimates (`300–400 m`) + **2,727** area, village, shared-point or conflicting-location estimates (at least `1,000 m`; some source disagreements are much larger).
* **Not located (`5.7%`, `492` stops):** these stops are listed without coordinates, including locations still to be checked.

### Location accuracy by nation

| Nation | Stops | Exact | Landmark | High total | Moderate (Postcode) | Street | Community | Low total |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| England | 6,452 | 2,921 (45.3%) | 28 (0.4%) | **45.7%** (2,949) | 14.3% (920) | 796 | 1,607 | 37.2% (2,403) |
| Scotland | 1,596 | 79 (4.9%) | 5 (0.3%) | **5.3%** (84) | 0.2% (3) | 297 | 959 | 78.7% (1,256) |
| Wales | 229 | 0 (0.0%) | 0 (0.0%) | **0.0%** (0) | 0.0% (0) | 36 | 147 | 79.9% (183) |
| Northern Ireland | 304 | 0 (0.0%) | 2 (0.7%) | **0.7%** (2) | 88.2% (268) | 7 | 14 | 6.9% (21) |
| **UK total** | **8,581** | **3,000 (35.0%)** | **35 (0.4%)** | **35.4% (3,035)** | **13.9% (1,191)** | **1,136** | **2,727** | **45.0% (3,863)** |

### Routing & timetable plausibility by nation

These are review flags, not confirmed errors. Gaps can include breaks, refuelling or unlisted activity; they are not assumed to be continuous driving. Travel-time flags compare estimated driving alone with the available gap, without assigning a break duration. Travel-time and long-leg checks below use published route legs; routes left out are counted separately after the table. The non-exact column counts flags, not necessarily different stops.

| Nation | Total flags | Travel-time mismatches | Detour reversals | Postcode conflicts | Legs over 50 km | Non-exact flags | Flags per 100 stops |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| England | 120 | 0 | 113 | 4 | 3 | 94 | 1.5% |
| Scotland | 46 | 0 | 36 | 4 | 6 | 46 | 2.9% |
| Wales | 3 | 0 | 3 | 0 | 0 | 3 | 1.3% |
| Northern Ireland | 4 | 0 | 4 | 0 | 0 | 4 | 1.3% |
| **UK total** | **173** | **0** | **156** | **8** | **9** | **147** | **1.7%** |

**Routes left out:** 326 route groups, including 229 with missing locations and 16 where estimated travel time is much longer than the timetable allows. Another 81 have other issues. See the [route omission report](../data/uk_mobile_library_route_omissions.csv) for each reason. These groups are not included in the published-leg travel-time figures above.

**Partial routes:** 10 route groups have separately routed sections around unlocated private visits. The gaps and journeys across them are not shown.

## Data gaps & limits

* **4 active services without stop datasets:** Ceredigion (`3` vans), Isle of Anglesey (`1` van), Sandwell (`1` van), and Wakefield (`1` van) have no stop dataset. Eilean Siar (`2` vans) has approximate area schedules, not individual stops.
* **Partial pre-2020 fleet & stop history:** [`history/`](../history/) holds pre-closure stops/vans for `11` of the `48` closed services and snapshots for `24` active ones; pre-2019 national van totals require CIPFA or DCMS returns.
* **Cross-check vs Arts Council England (2024):** Differences are verified in [`services.csv`](../services.csv) — **4** closed since ACE 2024 (`Barnet`, `Devon`, `North Tyneside`, `West Berkshire`), **1** marked closed in error (`Cornwall`, active with `144` stops), and **2** home-delivery services tagged as mobile (`Hackney`, `Windsor and Maidenhead`).
