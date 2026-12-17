# UK mobile libraries data briefing

Summary of UK mobile library provision, routes, location accuracy, and known data limits (December 2026 snapshot).

## Headline figures

* **Active services:** **59** of **210** UK library authorities run a mobile library (**54** with published timetables, **4** active without public timetables, **1** on-demand).
* **Closed & non-mobile authorities:** **48** have closed a mobile service since 2011; **103** run static branches and/or home delivery only.
* **Stops & fleet (54 published services):** **8,314** distinct stop locations (**8,503** scheduled route stops), **1,306** routes, and **108** vehicles (~**117** active vans UK-wide including the 5 non-public services).
* **Road travel:** **43,389.0 km (26,960.7 miles)** across **7,156** road legs (**908.2** driving hours; avg **6.06 km / 7.6 min** per leg).

## Breakdown by nation

| Nation | Authorities | Active (Published) | Active (Other) | Closed | No Mobile | Vans | Distinct stops | Route stops | Road km |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| England | 155 | 35 | 2 | 36 | 82 | 68 | 6,353 | 6,473 | 29,111.5 |
| Scotland | 32 | 13 | 1 | 8 | 10 | 22 | 1,431 | 1,493 | 11,532.9 |
| Wales | 22 | 5 | 2 | 4 | 11 | 5 | 246 | 250 | 1,463.2 |
| Northern Ireland | 1 | 1 | 0 | 0 | 0 | 13 | 284 | 287 | 1,281.4 |
| **UK total** | **210** | **54** | **5** | **48** | **103** | **108** | **8,314** | **8,503** | **43,389.0** |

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
| Norfolk | 950 | 952 | 3 | 2,143.6 |
| Suffolk | 487 | 487 | 3 | 2,007.4 |
| Lancashire | 481 | 498 | 5 | 1,145.9 |
| Highland | 453 | 469 | 5 | 6,059.3 |
| Nottinghamshire | 398 | 398 | 3 | 1,302.1 |
| Cambridgeshire | 375 | 387 | 1 | 1,449.7 |
| Wiltshire | 307 | 360 | 3 | 1,881.1 |
| LibrariesNI | 284 | 287 | 13 | 1,281.4 |

## Location accuracy

Every stop is graded in [`data/uk_mobile_library_stops_accuracy.csv`](../data/uk_mobile_library_stops_accuracy.csv) rather than assuming all coordinates are exact:

* **High confidence (`40.8%`, `3,469` stops UK-wide):** **2,874** exact stops traced to council map data or verified pins (`5–10 m`) + **595** matched landmarks (`35 m`).
* **Moderate confidence (`37.9%`, `3,219` stops):** Published postcode centres (Voronoi half-neighbour radius `25–1,500 m`, median `62 m`).
* **Low confidence (`20.8%`, `1,766` stops):** **911** street estimates (`300–400 m`) + **855** village/town centres or shared fallback points (`1,000–10,000 m`).
* **Not located (`0.6%`, `49` stops):** home visits and stops with no published location are listed without coordinates.

### Location accuracy by nation

| Nation | Stops | Exact | Landmark | High total | Moderate (Postcode) | Street | Community | Low total |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| England | 6,473 | 2,607 (40.3%) | 406 (6.3%) | **46.5%** (3,013) | 32.6% (2,108) | 689 | 621 | 20.2% (1,310) |
| Scotland | 1,493 | 243 (16.3%) | 167 (11.2%) | **27.5%** (410) | 46.1% (688) | 187 | 201 | 26.0% (388) |
| Wales | 250 | 1 (0.4%) | 21 (8.4%) | **8.8%** (22) | 72.0% (180) | 31 | 17 | 19.2% (48) |
| Northern Ireland | 287 | 23 (8.0%) | 1 (0.3%) | **8.4%** (24) | 84.7% (243) | 4 | 16 | 7.0% (20) |
| **UK total** | **8,503** | **2,874 (33.8%)** | **595 (7.0%)** | **40.8% (3,469)** | **37.9% (3,219)** | **911** | **855** | **20.8% (1,766)** |

### Routing & timetable plausibility by nation

| Nation | Total flags | Travel-time mismatches | Detour reversals | Postcode conflicts | Legs over 50 km | Non-exact flagged | Share of stops |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| England | 234 | 62 | 142 | 4 | 26 | 166 | 2.6% |
| Scotland | 192 | 61 | 75 | 21 | 35 | 144 | 9.6% |
| Wales | 7 | 3 | 3 | 0 | 1 | 7 | 2.8% |
| Northern Ireland | 12 | 2 | 6 | 0 | 4 | 12 | 4.2% |
| **UK total** | **445** | **128** | **226** | **25** | **66** | **329** | **3.9%** |

## Data gaps & limits

* **5 active services without public stop lists:** Ceredigion (`3` vans), Isle of Anglesey (`1` van), Sandwell (`1` van), Wakefield (`1` van), and Eilean Siar (`2` vans, on-demand) are confirmed running but do not publish stop-by-stop timetables.
* **Partial pre-2020 fleet & stop history:** [`history/`](../history/) holds pre-closure stops/vans for `11` of the `48` closed services and snapshots for `24` active ones; pre-2019 national van totals require CIPFA or DCMS returns.
* **Cross-check vs Arts Council England (2024):** Differences are verified in [`services.csv`](../services.csv) — **4** closed since ACE 2024 (`Barnet`, `Devon`, `North Tyneside`, `West Berkshire`), **1** marked closed in error (`Cornwall`, active with `144` stops), and **2** home-delivery services tagged as mobile (`Hackney`, `Windsor and Maidenhead`).
