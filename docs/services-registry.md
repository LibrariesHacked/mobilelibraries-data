---
layout: page
---

# UK library services list

[`services.csv`](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/services.csv) records mobile library status for UK library authorities, including abolished historic councils. The [briefing](briefing.md) gives current snapshot counts.

The `notes` field records known gaps, assumptions and unresolved source conflicts. An active service without a stop dataset may still have stops.

## Columns

| Column                      | Meaning                                                                                                          | Example                        |
| :-------------------------- | :--------------------------------------------------------------------------------------------------------------- | :----------------------------- |
| `local_authority`           | Common council name                                                                                              | `Conwy`                        |
| `official_name`             | Official legal council name                                                                                      | `Conwy County Borough Council` |
| `local_authority_code`      | 9-character GSS code                                                                                             | `W06000003`                    |
| `nation`                    | `England`, `Scotland`, `Wales`, or `Northern Ireland`                                                            | `Wales`                        |
| `authority_type`            | `County Council`, `Unitary Authority`, `London Borough`, `Metropolitan District`, `Council`, `Library Authority` | `Unitary Authority`            |
| `dataset_slug`              | Name used for `data/<slug>.csv` and `scripts/<slug>.py`                                                          | `conwy`                        |
| `has_mobile_service`        | Runs a mobile library (`Yes` / `No`)                                                                             | `Yes`                          |
| `status`                    | Current status                                                                                                   | `Active Verified`              |
| `confidence`                | Check level (`High` = checked against council timetable/site/data; `Medium` = urban baseline)                    | `High`                         |
| `service_discontinued_date` | Closure date (`YYYY`, `YYYY-MM`, or `YYYY-MM-DD`)                                                                | `2024-02`                      |
| `discontinuation_reason`    | Why it closed and what replaced it                                                                               | `Retired Feb 2024...`          |
| `source_url`                | Council timetable, consultation, or library page                                                                 | `https://www.conwy.gov.uk/...` |
| `source_format`             | Source file type (`HTML`, `PDF`, etc.)                                                                           | `HTML`                         |
| `content_hash`              | Source file hash                                                                                                 | —                              |
| `last_checked`              | Date last checked (`YYYY-MM-DD`)                                                                                 | `2026-12-09`                   |
| `last_updated`              | Date data last changed (`YYYY-MM-DD`)                                                                            | `2026-11-19`                   |
| `notes`                     | Fleet count, cycle, or check notes                                                                               | `2 vehicles; 3-weekly cycle`   |

## Status values

| Status                            | Meaning                                                         |
| :-------------------------------- | :-------------------------------------------------------------- |
| `Active Verified`                 | Active service with a stop or area dataset in `data/<slug>.csv` |
| `Active (No Public Timetable)`    | Active service without a public stop dataset                    |
| `Active - On Demand`              | Active on-demand / door-to-door service                         |
| `Temporarily Suspended`           | Not currently running, but not known to have closed permanently |
| `Discontinued`                    | Closed mobile service                                           |
| `No Mobile (Urban/Home Delivery)` | Static libraries and/or home delivery only                      |
| `Dissolved Historic Council`      | Replaced by newer unitary councils (excluded from active count) |
