# UK library services list

[`services.csv`](../services.csv) records mobile library status for all **216** UK library authorities (**210** active councils + **6** abolished historic councils).

## Columns

| Column | Meaning | Example |
| :--- | :--- | :--- |
| `local_authority` | Common council name | `Conwy` |
| `official_name` | Official legal council name | `Conwy County Borough Council` |
| `local_authority_code` | 9-character ONS code | `W06000003` |
| `nation` | `England`, `Scotland`, `Wales`, or `Northern Ireland` | `Wales` |
| `authority_type` | `County Council`, `Unitary Authority`, `London Borough`, `Metropolitan District`, `Council`, `Library Authority` | `Unitary Authority` |
| `dataset_slug` | Name used for `data/<slug>.csv` and `scripts/<slug>.py` | `conwy` |
| `has_mobile_service` | Runs a mobile library (`Yes` / `No`) | `Yes` |
| `status` | Current status (see below) | `Active Verified` |
| `confidence` | Check level (`High` = checked against council timetable/site/data; `Medium` = urban baseline) | `High` |
| `service_discontinued_date` | Closure date (`YYYY`, `YYYY-MM`, or `YYYY-MM-DD`) | `2024-02` |
| `discontinuation_reason` | Why it closed and what replaced it | `Retired Feb 2024...` |
| `source_url` | Council timetable, consultation, or library page | `https://www.conwy.gov.uk/...` |
| `source_format` | Source file type (`HTML`, `PDF`, `DOCX`, `ArcGIS`, `GeoJSON`, `KML`, `JSON API`, etc.) | `HTML` |
| `content_hash` | Source file hash (where tracked) | — |
| `last_checked` | Date last checked (`YYYY-MM-DD`) | `2026-12-09` |
| `last_updated` | Date data last changed (`YYYY-MM-DD`) | `2026-11-19` |
| `notes` | Fleet count, cycle, or check notes | `2 vehicles; 3-weekly cycle` |

## Coverage summary (210 active UK authorities)

| Status | Count | Meaning |
| :--- | :--- | :--- |
| `Active Verified` | 55 | Active service with a stop or area dataset in `data/<slug>.csv`; Eilean Siar contains area schedules, not individual stops |
| `Active (No Public Timetable)` | 4 | Active service without a public stop dataset (Ceredigion, Isle of Anglesey, Sandwell, Wakefield) |
| `Active - On Demand` | 0 | Active on-demand / door-to-door service |
| `Discontinued` | 48 | Closed mobile service; all 48 record verified closure dates/years |
| `No Mobile (Urban/Home Delivery)` | 103 | Static libraries and/or home delivery only |
| `Dissolved Historic Council` | 6 | Replaced by newer unitary councils (excluded from active count) |

**Confidence (all 216 rows):** **140 `High`**, **76 `Medium`** (city/urban authorities not individually re-scraped in this cycle).
