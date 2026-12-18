# UK mobile libraries data briefing

Summary of UK mobile library provision, routes, location accuracy, and known data limits (December 2026 snapshot).

> **About these figures:** This snapshot brings together council information and has passed automated checks. Location labels and distances are estimates, and some routes have been left out while they are checked. See the [list of omitted routes](../data/uk_mobile_library_route_omissions.csv) and [audit checkpoint](accuracy-audit-checkpoint.md) for more detail.

## Headline figures

* **Active services:** **59** of **210** UK library authorities run a mobile library (**54** with published timetables, **4** active without public timetables, **1** on-demand).
* **Closed & non-mobile authorities:** **48** have closed a mobile service since 2011; **103** run static branches and/or home delivery only.
* **Stops & fleet (54 published services):** **8,346** distinct stop locations (**8,553** scheduled route stops), **1,304** routes, and **106** vehicles (~**115** active vans UK-wide including the 5 non-public services).
* **Road travel:** **28,806.2 km (17,899.3 miles)** across **5,859** road legs (**631.4** driving hours; avg **4.92 km / 6.5 min** per leg).

## Breakdown by nation

| Nation | Authorities | Active (Published) | Active (Other) | Closed | No Mobile | Vans | Distinct stops | Route stops | Road km |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| England | 155 | 35 | 2 | 36 | 82 | 66 | 6,368 | 6,505 | 21,665.1 |
| Scotland | 32 | 13 | 1 | 8 | 10 | 22 | 1,432 | 1,494 | 4,753.0 |
| Wales | 22 | 5 | 2 | 4 | 11 | 5 | 246 | 250 | 1,168.0 |
| Northern Ireland | 1 | 1 | 0 | 0 | 0 | 13 | 300 | 304 | 1,220.0 |
| **UK total** | **210** | **54** | **5** | **48** | **103** | **106** | **8,346** | **8,553** | **28,806.2** |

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
| Nottinghamshire | 408 | 408 | 3 | 534.1 |
| Cambridgeshire | 375 | 387 | 1 | 1,240.5 |
| Wiltshire | 307 | 360 | 3 | 1,875.4 |
| LibrariesNI | 300 | 304 | 13 | 1,220.0 |

## Location accuracy

Every stop is graded in [`data/uk_mobile_library_stops_accuracy.csv`](../data/uk_mobile_library_stops_accuracy.csv) rather than assuming all coordinates are exact:

* **High confidence (`38.5%`, `3,295` stops UK-wide):** **2,738** exact stops traced to council map data or verified pins (`5–10 m`) + **557** matched landmarks (`35 m`).
* **Moderate confidence (`35.1%`, `3,000` stops):** Published postcode centres (Voronoi half-neighbour radius `25–1,500 m`, median `62 m`).
* **Low confidence (`24.5%`, `2,092` stops):** **964** street estimates (`300–400 m`) + **1,128** village/town centres or shared fallback points (`1,000–10,000 m`).
* **Not located (`1.9%`, `166` stops):** these stops are listed without coordinates, including locations still to be checked.

### Location accuracy by nation

| Nation | Stops | Exact | Landmark | High total | Moderate (Postcode) | Street | Community | Low total |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| England | 6,505 | 2,538 (39.0%) | 373 (5.7%) | **44.8%** (2,911) | 28.9% (1,877) | 738 | 877 | 24.8% (1,615) |
| Scotland | 1,494 | 200 (13.4%) | 163 (10.9%) | **24.3%** (363) | 45.9% (685) | 190 | 216 | 27.2% (406) |
| Wales | 250 | 0 (0.0%) | 20 (8.0%) | **8.0%** (20) | 72.0% (180) | 32 | 17 | 19.6% (49) |
| Northern Ireland | 304 | 0 (0.0%) | 1 (0.3%) | **0.3%** (1) | 84.9% (258) | 4 | 18 | 7.2% (22) |
| **UK total** | **8,553** | **2,738 (32.0%)** | **557 (6.5%)** | **38.5% (3,295)** | **35.1% (3,000)** | **964** | **1,128** | **24.5% (2,092)** |

### Routing & timetable plausibility by nation

| Nation | Total flags | Travel-time mismatches | Detour reversals | Postcode conflicts | Legs over 50 km | Non-exact flagged | Share of stops |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| England | 138 | 0 | 129 | 4 | 5 | 101 | 1.6% |
| Scotland | 97 | 0 | 74 | 18 | 5 | 74 | 5.0% |
| Wales | 4 | 0 | 3 | 0 | 1 | 4 | 1.6% |
| Northern Ireland | 9 | 0 | 5 | 0 | 4 | 9 | 3.0% |
| **UK total** | **248** | **0** | **211** | **22** | **15** | **188** | **2.2%** |

## Data gaps & limits

* **5 active services without public stop lists:** Ceredigion (`3` vans), Isle of Anglesey (`1` van), Sandwell (`1` van), Wakefield (`1` van), and Eilean Siar (`2` vans, on-demand) are confirmed running but do not publish stop-by-stop timetables.
* **Partial pre-2020 fleet & stop history:** [`history/`](../history/) holds pre-closure stops/vans for `11` of the `48` closed services and snapshots for `24` active ones; pre-2019 national van totals require CIPFA or DCMS returns.
* **Cross-check vs Arts Council England (2024):** Differences are verified in [`services.csv`](../services.csv) — **4** closed since ACE 2024 (`Barnet`, `Devon`, `North Tyneside`, `West Berkshire`), **1** marked closed in error (`Cornwall`, active with `144` stops), and **2** home-delivery services tagged as mobile (`Hackney`, `Windsor and Maidenhead`).
