# Data quality, assurance, and AI provenance

This page sets out how stop records are verified, how coordinate uncertainty and routing plausibility are measured, and how councils are asked to audit the dataset each year.

## 1. AI provenance and audit trail

* **No AI-generated stops:** AI has **not** been used to invent, estimate, or hallucinate any stop names, times, or schedules.
* **Scripted extraction since 2016:** Data collection started in 2016 using council-specific Python scripts (`scripts/<council>.py`). AI has only assisted in writing and maintaining those extraction scripts.
* **Full source traceability:** Every stop in [`data/uk_mobile_library_stops.csv`](../data/uk_mobile_library_stops.csv) links via `timetable` to its official council page and is backed by an archived raw source file in `raw/<council>/<YYYY-MM-DD>/` (HTML, PDF, DOCX, ArcGIS JSON, or Google My Maps KML).
* **Automated validation:** [`scripts/validate.py`](../scripts/validate.py) enforces Frictionless Table Schema types, 5-decimal coordinate precision, RFC 5545 repeat rules, chronological `arrival <= departure`, clean single-line text, and route-trip integrity on every push ([`monitor.yml`](../.github/workflows/monitor.yml)).

## 2. Coordinate margin of error

Rather than assuming every map pin is exact, [`data/uk_mobile_library_stops_accuracy.csv`](../data/uk_mobile_library_stops_accuracy.csv) assigns each stop a tier and an estimated error radius (`estimated_radius_m`):

* **Exact (`5–10 m`):** Council GIS/KML coordinates or manually verified pins (`manual_verified`, `council_gis`).
* **Named landmark (`35 m`):** Matched physical building or named point of interest (`osm_poi`, `gazetteer_poi`).
* **Published postcode (`25–1,500 m`, median `62 m`):** For stops with a *council-published* UK postcode (`postcode_centroid`), [`scripts/compute_postcode_radii.py`](../scripts/compute_postcode_radii.py) measures half the median distance to the nearest 3 neighbouring postcodes via Postcodes.io — giving tighter radii in towns (`~25–80 m`) and realistic wider radii in sparse rural parishes (`up to 1,500 m`).
* **Street or village centre (`300–1,000 m`):** Road midpoints (`osm_street_approx`, `street_approximate`) or village/town centre fallbacks (`settlement_centroid`).

## 3. Timetable and routing plausibility checks

[`scripts/audit_plausibility.py`](../scripts/audit_plausibility.py) runs automatically during `combine.py` and writes [`data/uk_mobile_library_plausibility.csv`](../data/uk_mobile_library_plausibility.csv):

* **Travel-time mismatch (`travel_time_mismatch`):** Flags legs where OSRM road driving time exceeds the timetable gap (`next arrival - previous departure`) by more than `10 minutes` and more than `1.8x`.
* **Route doubling-back (`route_detour_reversal`):** Flags intermediate stops `B` in `(A -> B -> C)` that jump out `>3 km` and double back (`>6 km` excess and `>3.0x` direct `A -> C` distance).

Both flags include `accuracy_tier` so non-exact stops (`postcode`, `street`, `community`) with high detours or impossible driving times can be prioritised for manual Street View or council verification.

## 4. Annual FOI & council verification

Annual Freedom of Information requests and council sign-offs are tracked across all **59** active mobile library services in [`history/foi_tracking.csv`](../history/foi_tracking.csv) (`request_year`, `request_sent_date`, `response_date`, `response_status`, `coordinates_supplied`, `timetable_verified`).

### FOI request template

Phrased to request **unpublished** structured coordinates and fleet records so councils cannot refuse under Section 21 FOIA ("already accessible via web timetable"):

```text
Subject: Freedom of Information Request – Mobile library stop coordinates and current timetable verification

Dear Information Governance Team,

Under the Freedom of Information Act 2000 [or Freedom of Information (Scotland) Act 2002], please provide the following information held by the council regarding your mobile library service:

1. Structured stop coordinates: The geographic coordinates (Eastings/Northings or Latitude/Longitude) held internally by the council or its routing/fleet software for each current mobile library stop. Public web timetables typically list place names or postcodes rather than exact stopping-point coordinates, so these coordinates are not published on the council website.
2. Current schedule & fleet count: The current stop-by-stop timetable (stop name, day, arrival and departure times, visit frequency, vehicle/route name) and the number of active mobile library vehicles currently operated.
3. Verification of existing open record: We currently publish an open dataset of your mobile library stops compiled from public council documents at:
   https://github.com/librarieshacked/mobilelibraries-data/blob/main/data/<council_slug>.csv
   If easier than generating a new extract, please confirm whether those listed stops, times, and locations are complete and accurate as of today, or highlight any corrections.

Please provide the data in a machine-readable format (CSV, Excel, GeoJSON, or KML) if held in that form.

Yours faithfully,
[Your name]
```
