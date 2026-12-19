# UK mobile libraries data briefing

Summary of UK mobile library provision, routes, location accuracy, and known data limits (December 2026 snapshot).

> **Work in progress:** These figures have not been verified by the services and are not an official census. Stop records mix timetable periods, including expired and future schedules, so their count is not a count of stops operating today. The source of each coordinate is not yet consistently recorded; locations and derived routes are not source-assured. Automated checks do not establish factual accuracy. See the [omission report](../data/uk_mobile_library_route_omissions.csv) and [audit checkpoint](accuracy-audit-checkpoint.md) before using the figures.

## Headline figures

* **Active services:** **59** of **210** UK library authorities run a mobile library (**54** with published timetables, **4** active without public timetables, **1** on-demand).
* **Closed & non-mobile authorities:** **48** have closed a mobile service since 2011; **103** run static branches and/or home delivery only.
* **Stops & fleet (54 published services):** **8,346** distinct stop locations (**8,559** scheduled route stops), **1,305** routes, and **106** vehicles (~**115** active vans UK-wide including the 5 non-public services).
* **Road travel:** **31,250.9 km (19,418.4 miles)** across **6,232** road legs (**684.8** driving hours; avg **5.01 km / 6.6 min** per leg).

## Breakdown by nation

| Nation | Authorities | Active (Published) | Active (Other) | Closed | No Mobile | Vans | Distinct stops | Route stops | Road km |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| England | 155 | 35 | 2 | 36 | 82 | 66 | 6,368 | 6,505 | 23,187.6 |
| Scotland | 32 | 13 | 1 | 8 | 10 | 22 | 1,432 | 1,494 | 5,537.9 |
| Wales | 22 | 5 | 2 | 4 | 11 | 5 | 246 | 256 | 1,259.6 |
| Northern Ireland | 1 | 1 | 0 | 0 | 0 | 13 | 300 | 304 | 1,265.5 |
| **UK total** | **210** | **54** | **5** | **48** | **103** | **106** | **8,346** | **8,559** | **31,250.9** |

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
| Norfolk | 950 | 952 | 3 | 2,147.5 |
| Suffolk | 487 | 487 | 3 | 1,916.9 |
| Lancashire | 481 | 498 | 5 | 1,086.2 |
| Highland | 453 | 469 | 5 | 1,206.4 |
| Nottinghamshire | 408 | 408 | 3 | 667.6 |
| Cambridgeshire | 375 | 387 | 1 | 1,240.5 |
| Wiltshire | 307 | 360 | 3 | 1,875.4 |
| LibrariesNI | 300 | 304 | 13 | 1,265.5 |

## Coordinate sources

This is an **incomplete provenance audit**, not a final source breakdown. Counts are stop records, not distinct places. A recorded source is not proof of an exact stopping position. Records pending source documentation still need refreshing or removal of their coordinates.

| Recorded method | Stop records |
| :--- | ---: |
| Council map | 50 |
| No coordinate | 10 |
| OpenStreetMap | 166 |
| Other recorded source (community_reference) | 1 |
| Postcode lookup | 152 |
| Source documentation pending | 8,180 |

## Location accuracy

Every stop has an estimated location grade in [`data/uk_mobile_library_stops_accuracy.csv`](../data/uk_mobile_library_stops_accuracy.csv). These grades do not establish coordinate provenance, are not a completed stop-by-stop audit, and the distances are not guaranteed limits. Coordinates without documented sources must be refreshed or removed while retaining the stop:

* **Higher-detail locations (`0.9%`, `77` stop records):** **41** council map coordinates or reviewed overrides (`5–10 m`) and **36** mapped landmarks (`35 m`). A map coordinate still needs to be checked against the stop.
* **Postcode-labelled (`1.8%`, `152` records):** Estimated distance `25–845 m`, median `49 m`. The label alone does not prove the coordinate was derived from a postcode.
* **Low confidence (`97.2%`, `8,320` stops):** **43** street estimates (`300–400 m`) + **8,277** area, village, shared-point or conflicting-location estimates (at least `1,000 m`; some source disagreements are much larger).
* **Not located (`0.1%`, `10` stops):** these stops are listed without coordinates, including locations still to be checked.

### Location accuracy by nation

| Nation | Stops | Exact | Landmark | High total | Moderate (Postcode) | Street | Community | Low total |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| England | 6,505 | 0 (0.0%) | 28 (0.4%) | **0.4%** (28) | 2.3% (150) | 28 | 6,296 | 97.2% (6,324) |
| Scotland | 1,494 | 41 (2.7%) | 6 (0.4%) | **3.1%** (47) | 0.1% (2) | 8 | 1,430 | 96.3% (1,438) |
| Wales | 256 | 0 (0.0%) | 0 (0.0%) | **0.0%** (0) | 0.0% (0) | 0 | 256 | 100.0% (256) |
| Northern Ireland | 304 | 0 (0.0%) | 2 (0.7%) | **0.7%** (2) | 0.0% (0) | 7 | 295 | 99.3% (302) |
| **UK total** | **8,559** | **41 (0.5%)** | **36 (0.4%)** | **0.9% (77)** | **1.8% (152)** | **43** | **8,277** | **97.2% (8,320)** |

### Routing & timetable plausibility by nation

These are review flags, not confirmed errors. Gaps can include breaks, refuelling or unlisted activity; they are not assumed to be continuous driving. Travel-time flags compare estimated driving alone with the available gap, without assigning a break duration. Travel-time and long-leg checks below use published route legs; routes left out are counted separately after the table. The non-exact column counts flags, not necessarily different stops.

| Nation | Total flags | Travel-time mismatches | Detour reversals | Postcode conflicts | Legs over 50 km | Non-exact flags | Flags per 100 stops |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| England | 146 | 0 | 136 | 4 | 6 | 146 | 2.2% |
| Scotland | 98 | 0 | 75 | 18 | 5 | 97 | 6.5% |
| Wales | 4 | 0 | 3 | 0 | 1 | 4 | 1.6% |
| Northern Ireland | 9 | 0 | 5 | 0 | 4 | 9 | 3.0% |
| **UK total** | **257** | **0** | **219** | **22** | **16** | **256** | **3.0%** |

**Routes left out:** 143 route groups, including 4 with missing locations and 50 where estimated travel time is much longer than the timetable allows. Another 89 have other issues. See the [route omission report](../data/uk_mobile_library_route_omissions.csv) for each reason. These groups are not included in the published-leg travel-time figures above.

**Partial routes:** 0 route groups have separately routed sections around unlocated private visits. The gaps and journeys across them are not shown.

## Data gaps & limits

* **5 active services without public stop lists:** Ceredigion (`3` vans), Isle of Anglesey (`1` van), Sandwell (`1` van), Wakefield (`1` van), and Eilean Siar (`2` vans, on-demand) are confirmed running but do not publish stop-by-stop timetables.
* **Partial pre-2020 fleet & stop history:** [`history/`](../history/) holds pre-closure stops/vans for `11` of the `48` closed services and snapshots for `24` active ones; pre-2019 national van totals require CIPFA or DCMS returns.
* **Cross-check vs Arts Council England (2024):** Differences are verified in [`services.csv`](../services.csv) — **4** closed since ACE 2024 (`Barnet`, `Devon`, `North Tyneside`, `West Berkshire`), **1** marked closed in error (`Cornwall`, active with `144` stops), and **2** home-delivery services tagged as mobile (`Hackney`, `Windsor and Maidenhead`).
