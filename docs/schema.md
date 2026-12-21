---
layout: page
---

# Data fields and visit schedules

Schema file: [`schemas/mobile-library-stops.json`](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/schemas/mobile-library-stops.json).

## Stop columns (19 fields)

| Column                 | Type   | Req | Meaning                                                                                                                                                   | Example                        |
| :--------------------- | :----- | :-- | :-------------------------------------------------------------------------------------------------------------------------------------------------------- | :----------------------------- |
| `local_authority`      | string | Yes | Council name                                                                                                                                              | `Conwy`                        |
| `local_authority_code` | string | Yes | 9-character GSS code (`data/library-services.csv`)                                                                                                        | `W06000003`                    |
| `mobile_name`          | string | Yes | Van or mobile library name                                                                                                                                | `Mobile Library 1`             |
| `route`                | string | Yes | Route or cycle name                                                                                                                                       | `Week 1 Tuesday`               |
| `community`            | string | No  | Village, town, or area                                                                                                                                    | `Cerrigydrudion`               |
| `stop`                 | string | Yes | Stop name                                                                                                                                                 | `Parish Hall Car Park`         |
| `address`              | string | No  | Street address or directions                                                                                                                              | `High Street, Cerrigydrudion`  |
| `postcode`             | string | No  | UK postcode (`AA9A 9AA`)                                                                                                                                  | `LL21 4ST`                     |
| `geox`                 | number | No  | Longitude (WGS84, 5 decimal places)                                                                                                                       | `-3.56120`                     |
| `geoy`                 | number | No  | Latitude (WGS84, 5 decimal places)                                                                                                                        | `53.02340`                     |
| `day`                  | string | Yes | Weekday (`Monday`–`Sunday`)                                                                                                                               | `Tuesday`                      |
| `type`                 | string | Yes | `Public`, `Private`, `Dynamic` or `Other`                                                                                                                 | `Public`                       |
| `arrival`              | time   | Yes | 24-hour arrival (`HH:MM`)                                                                                                                                 | `10:15`                        |
| `departure`            | time   | Yes | 24-hour departure (`HH:MM`)                                                                                                                               | `11:00`                        |
| `frequency`            | string | Yes | RFC 5545 repeat rule                                                                                                                                      | `FREQ=WEEKLY;INTERVAL=3`       |
| `start`                | date   | Yes | First date the stop is visited (`YYYY-MM-DD`); `frequency` is expanded from it, so it must fall on `day` (or on the stated nth weekday for monthly rules) | `2026-01-06`                   |
| `end`                  | date   | No  | Timetable end date (`YYYY-MM-DD`). Blank unless the council publishes one                                                                                 | `2026-12-23`                   |
| `exceptions`           | string | No  | Comma-separated dates (`YYYY-MM-DD,YYYY-MM-DD`)                                                                                                           | `2026-05-04,2026-05-25`        |
| `timetable`            | uri    | No  | Source timetable link                                                                                                                                     | `https://www.conwy.gov.uk/...` |

Records may describe past or future timetables. A blank `end` does not mean a schedule is current, and some services only publish their next timetable.

**Start dates.** The `start` date comes from the earliest listed visit, or from the source's cycle start using [`first_visit_date()`](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/scripts/start_dates.py). The helper finds the matching weekday, offset by N-1 weeks for a "Week N" route. Validation rejects dates inconsistent with the rule. If the council publishes an undated cycle, the reference is nominal: the weekday and week order are right, but the calendar week for "Week 1" remains unverified. The [external schema](https://schema.librarydata.uk/mobile-library-stops) describes the fields in more detail.

**Private stops.** Some private venues, such as schools, have public locations and can be located. `Dynamic` is used for area visits without a fixed stop.

**Unique row key:** `["local_authority_code", "mobile_name", "route", "stop", "day", "arrival"]`.

## Exceptions & repeat rules (`frequency`)

- **`exceptions`:** Blank or comma-separated `YYYY-MM-DD` dates only (no text like `"Bank holidays"`).
- **Weekly / multi-weekly:** `FREQ=WEEKLY;INTERVAL=1` (weekly), `INTERVAL=2` (every 2 weeks), `INTERVAL=3` (every 3 weeks), `INTERVAL=4` (every 4 weeks).
- **Monthly by weekday:** `FREQ=MONTHLY;BYDAY=1MO` (1st Monday), `3TH` (3rd Thursday), `2WE,4WE` (2nd & 4th Wednesday).
