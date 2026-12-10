# UK mobile libraries data briefing

Summary of UK mobile library provision, routes, location accuracy, and known data limits (December 2026 snapshot).

## Headline figures

* **Active services:** **59** of **210** UK library authorities run a mobile library (**54** with published timetables, **4** active without public timetables, **1** on-demand).
* **Closed & non-mobile authorities:** **48** have closed a mobile service since 2011; **103** run static branches and/or home delivery only.
* **Stops & fleet (54 published services):** **8,275** distinct stop locations (**8,463** scheduled route stops), **1,298** routes, and **109** vehicles (~**118** active vans UK-wide including the 5 non-public services).
* **Road travel:** **57,637.8 km (35,814.5 miles)** across **7,165** road legs (**1,125.7** driving hours; avg **8.04 km / 9.4 min** per leg).

## Breakdown by nation

| Nation | Authorities | Active (Published) | Active (Other) | Closed | No Mobile | Vans | Distinct stops | Route stops | Road km |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| England | 155 | 35 | 2 | 36 | 82 | 68 | 6,313 | 6,432 | 36,011.0 |
| Scotland | 32 | 13 | 1 | 8 | 10 | 23 | 1,432 | 1,494 | 18,133.4 |
| Wales | 22 | 5 | 2 | 4 | 11 | 5 | 246 | 250 | 1,796.8 |
| Northern Ireland | 1 | 1 | 0 | 0 | 0 | 13 | 284 | 287 | 1,696.7 |
| **UK total** | **210** | **54** | **5** | **48** | **103** | **109** | **8,275** | **8,463** | **57,637.8** |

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
| Suffolk | 487 | 487 | 3 | 2,271.6 |
| Lancashire | 481 | 498 | 5 | 1,145.9 |
| Highland | 453 | 469 | 5 | 11,704.7 |
| Nottinghamshire | 398 | 398 | 3 | 3,229.5 |
| Cambridgeshire | 375 | 387 | 1 | 1,449.7 |
| Wiltshire | 307 | 360 | 3 | 1,977.4 |
| LibrariesNI | 284 | 287 | 13 | 1,696.7 |

## Location accuracy

Every stop is graded in [`data/uk_mobile_library_stops_accuracy.csv`](../data/uk_mobile_library_stops_accuracy.csv) rather than assuming all coordinates are exact:

* **High confidence (`41.5%`, `3,516` stops):** **2,993** exact council GIS or verified pins (`5–10 m`) + **523** matched landmarks (`35 m`).
* **Moderate confidence (`42.1%`, `3,560` stops):** Postcode centres (`200 m`).
* **Low confidence (`16.4%`, `1,387` stops):** **760** street estimates (`300–400 m`) + **627** village/town centres (`1,000 m`).

## Data gaps & limits

* **5 active services without public stop lists:** Ceredigion (`3` vans), Isle of Anglesey (`1` van), Sandwell (`1` van), Wakefield (`1` van), and Eilean Siar (`2` vans, on-demand) are confirmed running but do not publish stop-by-stop timetables.
* **Partial pre-2020 fleet & stop history:** [`history/`](../history/) holds pre-closure stops/vans for `11` of the `48` closed services and snapshots for `24` active ones; pre-2019 national van totals require CIPFA or DCMS returns.
* **Cross-check vs Arts Council England (2024):** Differences are verified in [`services.csv`](../services.csv) — **4** closed since ACE 2024 (`Barnet`, `Devon`, `North Tyneside`, `West Berkshire`), **1** marked closed in error (`Cornwall`, active with `144` stops), and **2** home-delivery services tagged as mobile (`Hackney`, `Windsor and Maidenhead`).
