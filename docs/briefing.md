---
layout: page
---

# UK mobile libraries data briefing

This is the most complete compilation of UK mobile library data currently available. It brings together published stop and timetable information from across the UK, with source references and an assessment of location accuracy. This briefing describes the December 2026 snapshot; the data is being reviewed and improved over time.

> **About this snapshot:** This is not an official census or a live timetable. Some records are incomplete, out of date or approximate, and automated checks cannot prove that a stop is correct. For current travel information, check with the library service.

> **Incomplete coverage:** Eilean Siar, Highland, Flintshire have partial or approximate datasets. See the [service registry](services-registry.md) for details.


## Where the data comes from

Stop names, schedules and service details are allcollected from information published by library services, such as timetables and maps. The [service registry](services-registry.md) records source details, links to source information where available, and notes when it was last checked. Archived source files are kept in the project.

Coordinates come from several sources: council maps and geographic data, reviewed stop-specific corrections, and open geographic data such as OpenStreetMap and Postcodes.io. Postcodes.io provides place and postcode lookups based on UK postcode and place-name datasets. Each located stop has a recorded coordinate source and reference in the [location accuracy file](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/data/uk_mobile_library_stops_accuracy.csv). A source reference explains where a coordinate came from; it does not prove that the vehicle stops at that exact point. Stops without enough location evidence are retained without coordinates.

See [location sources and methods](geocoding.md) for details, including how source conflicts and approximate locations are handled. Reuse requirements vary by source. See the [source and attribution notes](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/README.md#data-sources-and-attribution).

## Headline figures

* **Active services:** **60** of **210** UK library authorities run a mobile library (**55** with stop or area datasets, **5** active without stop datasets, **0** on-demand).
* **Other authorities:** **1** temporarily suspended; **47** discontinued; **102** with static branches and/or home delivery only.
* **Stops & fleet (55 published services):** **8,306** named stop/area combinations (**8,581** schedule records), **1,314** routes, and **107** vehicles recorded in those datasets. Names do not establish distinct physical stops.

## Service and dataset coverage

The registry covers **210** library authorities. Published stop or area datasets are available for **55** active services; another **5** active services do not have a stop dataset in this compilation. Counts by nation:

| Nation | Authorities | Active (published dataset) | Active (no stop dataset) | Suspended | Discontinued | No mobile service |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| England | 155 | 35 | 2 | 0 | 36 | 82 |
| Scotland | 32 | 14 | 1 | 1 | 7 | 9 |
| Wales | 22 | 5 | 2 | 0 | 4 | 11 |
| Northern Ireland | 1 | 1 | 0 | 0 | 0 | 0 |
| **UK total** | **210** | **55** | **5** | **1** | **47** | **102** |

## Coordinate sources

These counts show the recorded coordinate source for schedule records, not distinct places. Council maps and geographic data provide the largest directly authority-sourced group. Other coordinates come from open geographic lookups or a documented community reference. Some sources and stop matches still need checking; a recorded source does not prove where the vehicle stops.

| Recorded method | Stop records |
| :--- | ---: |
| Community reference | 126 |
| Council map or GIS | 3,009 |
| No coordinate | 37 |
| OpenStreetMap | 1,413 |
| Postcodes.io place lookup | 2,386 |
| Postcodes.io postcode lookup | 1,192 |
| Reviewed manual override | 418 |

## Location accuracy

The [accuracy file](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/data/uk_mobile_library_stops_accuracy.csv) grades each record. Grades and distances are estimates, not proof of stopping positions:

* **Higher-detail locations (`36.3%`, `3,116` stop records):** **3,000** council map coordinates or reviewed overrides (`5–10 m`) and **116** mapped landmarks (estimated radii are recorded per stop). A map coordinate still needs to be checked against the stop.
* **Postcode-labelled (`14.0%`, `1,201` records):** Estimated distance `25–1,500 m`, median `58 m`. The label alone does not prove the coordinate was derived from a postcode.
* **Low confidence (`49.3%`, `4,227` stops):** **1,282** street estimates (usually `300–400 m`; reviewed distances vary) + **2,945** area, village, shared-point or conflicting-location estimates (at least `1,000 m`; some source disagreements are much larger).
* **Not located (`0.4%`, `37` stops):** these stops are listed without coordinates, including locations still to be checked.

### Location accuracy by nation

| Nation | Stops | Exact | Landmark | High total | Moderate (Postcode) | Street | Community | Low total |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| England | 6,452 | 2,921 (45.3%) | 51 (0.8%) | **46.1%** (2,972) | 14.3% (924) | 842 | 1,712 | 39.6% (2,554) |
| Scotland | 1,596 | 79 (4.9%) | 55 (3.4%) | **8.4%** (134) | 0.4% (7) | 385 | 1,035 | 89.0% (1,420) |
| Wales | 229 | 0 (0.0%) | 7 (3.1%) | **3.1%** (7) | 0.9% (2) | 41 | 179 | 96.1% (220) |
| Northern Ireland | 304 | 0 (0.0%) | 3 (1.0%) | **1.0%** (3) | 88.2% (268) | 14 | 19 | 10.9% (33) |
| **UK total** | **8,581** | **3,000 (35.0%)** | **116 (1.4%)** | **36.3% (3,116)** | **14.0% (1,201)** | **1,282** | **2,945** | **49.3% (4,227)** |

The higher-detail locations are the strongest basis for precise mapping, while postcode, street and area estimates can still help show broad service coverage. These confidence categories make it easier to judge whether a particular dataset is suitable for a specific purpose. As better source data is found and records are reviewed, this will continue to improve.

### Routing & timetable plausibility by nation

These are review flags, not confirmed errors. Travel-time flags compare estimated driving alone with the available gap, without assuming a break. Travel-time and long-leg checks use published legs and omissions are counted below. The non-exact column counts flags, not necessarily different stops. See [how we check the data](assurance.md#checking-timetables-and-routes).

| Nation | Total flags | Travel-time mismatches | Detour reversals | Postcode conflicts | Legs over 50 km | Non-exact flags | Flags per 100 stops |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| England | 129 | 0 | 119 | 4 | 6 | 102 | 1.6% |
| Scotland | 29 | 0 | 23 | 0 | 6 | 28 | 1.8% |
| Wales | 5 | 0 | 5 | 0 | 0 | 5 | 2.2% |
| Northern Ireland | 4 | 0 | 4 | 0 | 0 | 4 | 1.3% |
| **UK total** | **167** | **0** | **151** | **4** | **12** | **139** | **1.6%** |

**Routes left out:** 129 route groups, including 14 with missing locations and 11 where estimated travel time is much longer than the timetable allows. Another 104 have other issues. See the [route omission report](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/data/uk_mobile_library_route_omissions.csv) for each reason. These groups are not included in the published-leg travel-time figures above.

**Partial routes:** 6 route groups have separately routed sections around unlocated private visits. The gaps and journeys across them are not shown.

## Data gaps & limits

* **Active services without stop datasets:** Sandwell, Wakefield, Renfrewshire, Ceredigion, Isle of Anglesey.
* **Temporarily suspended services:** Argyll and Bute.
* **Historical records:** Older stop and vehicle records are available in [`history/`](https://github.com/LibrariesHacked/mobilelibraries-data/tree/main/history/), but coverage is incomplete.
