# How we check the data

We bring together council information and use automated checks to help keep the dataset consistent. This page explains those checks, how locations are described and where further review is needed.

> **Further checks:** Location labels and distances are estimates. Even if a point appears on a council map, we have not always checked that it marks the right stop. See the [audit checkpoint](accuracy-audit-checkpoint.md) for known gaps.

For the step-by-step review and progress for every council with a published
stop list, see the [council audit checklist](council-audit.md).

## 1. AI provenance and audit trail

* **December 2026 audit:** AI assistants helped audit and change stop records and scrapers. Changes are recorded in version control but still require independent source review; some recurrence phases remain uncertain.
* **Scripted extraction since 2016:** Data collection started in 2016 using council-specific Python scripts (`scripts/<council>.py`). AI has only assisted in writing and maintaining those extraction scripts.
* **Source traceability:** Records can include a `timetable` link and council source material is archived under `raw/`, but completeness and record-level traceability have not yet been independently verified.
* **Automated validation:** [`scripts/validate.py`](../scripts/validate.py) enforces Frictionless Table Schema types, 5-decimal coordinate precision, RFC 5545 repeat rules, chronological `arrival <= departure`, clean single-line text, and route-trip integrity on every push ([`monitor.yml`](../.github/workflows/monitor.yml)).

## 2. Coordinate margin of error

Rather than assuming every map pin is exact, [`data/uk_mobile_library_stops_accuracy.csv`](../data/uk_mobile_library_stops_accuracy.csv) assigns each stop a tier and an estimated error radius (`estimated_radius_m`):

* **Exact (`5–10 m`):** Explicitly reviewed overrides (`manual_verified`) or coordinates found in the council's archived map data (`council_gis`). Some map points have been matched by stop name and time; others are matched by coordinate using [`scripts/verify_gis_provenance.py`](../scripts/verify_gis_provenance.py). Old manual pins were removed; a coordinate match alone does not confirm that it belongs to the right stop.
* **Named landmark (`35 m`):** Matched physical building or named point of interest (`osm_poi`, `gazetteer_poi`).
* **Postcode centre (`25–1,500 m`, median `62 m`):** For stops located using a UK postcode (`postcode_centroid`), [`scripts/compute_postcode_radii.py`](../scripts/compute_postcode_radii.py) measures half the median distance to the nearest 3 neighbouring postcodes via Postcodes.io. Postcodes may come from the council or a geographic lookup; the source has not been checked for every stop.
* **Street or village centre (`300–1,000 m`):** Road midpoints (`osm_street_approx`, `street_approximate`) or village/town centre fallbacks (`settlement_centroid`).
* **Area estimates (`1,000 m or more`):** A settlement, mapped area or nearby feature can give an approximate location (`osm_settlement`, `osm_area`, `community_reference`). A council map point with an uncertain match is recorded separately (`council_map_estimate`). Some cover several kilometres; see the source notes for the reason.
* **Shared or conflicting points (`1,000–10,000+ m`):** A point shared by 5+ different stops (`shared_fallback_point`), or a coordinate more than 2 km from its own postcode centroid, is graded `community` rather than `postcode`.
* **Not located (`unlocated`):** Stops without coordinates, including locations still to be checked.

## 3. Timetable and routing plausibility checks

[`scripts/audit_plausibility.py`](../scripts/audit_plausibility.py) runs automatically during `combine.py` and writes [`data/uk_mobile_library_plausibility.csv`](../data/uk_mobile_library_plausibility.csv):

* **Travel-time mismatch (`travel_time_mismatch`):** Flags legs where OSRM road driving time exceeds the timetable gap (`next arrival - previous departure`) by more than `10 minutes` and more than `1.8x`.
* **Route doubling-back (`route_detour_reversal`):** Flags intermediate stops `B` in `(A -> B -> C)` that jump out `>3 km` and double back (`>6 km` excess and `>3.0x` direct `A -> C` distance).

* **Postcode conflict (`postcode_coordinate_mismatch`):** Flags stops whose coordinate is `>5 km` from the centroid of their own postcode (one of the two is wrong).
* **Long leg (`long_leg`):** Flags routed legs `>50 km`, which usually mean a mis-located stop. The summary reports their total separately.

All flags include `accuracy_tier` so non-exact stops (`postcode`, `street`, `community`) with high detours or impossible driving times can be prioritised for manual Street View or council verification.
Routes omitted because estimated travel time exceeds the timetable are listed
in the [omission report](../data/uk_mobile_library_route_omissions.csv), not
in the published-leg travel-time count. The briefing reports both.

## 4. Annual FOI & council verification

Annual Freedom of Information requests and council sign-offs are tracked across all **59** active mobile library services in [`history/foi_tracking.csv`](../history/foi_tracking.csv) (`request_year`, `request_sent_date`, `response_date`, `response_status`, `coordinates_supplied`, `timetable_verified`).

### FOI request template

This template requests structured coordinates and fleet records as well as a
check of the public data. Councils may not hold all the requested information,
and their responses may be subject to exemptions:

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

## 5. Verification status (December 2026)

Not every council has had the same level of checking. The earlier field-by-field
review below covered 21 authorities' schedule fields, not every location or
service status. There are also [12 more detailed working reports](audit-reports/2026-12-17/),
but these still need independent source review. The remaining authorities have
had varying levels of checks, not a complete audit.

* **Checked field by field against the archived source (stops, days, times, frequency, route labels) and corrected where wrong:** Birmingham, Cheshire West and Chester, Conwy, East Riding of Yorkshire, Edinburgh, Flintshire, Hillingdon, Leicester, Midlothian, Neath Port Talbot, North Somerset, North Yorkshire, Peterborough, Portsmouth, Shetland Islands, Staffordshire, Suffolk, West Dunbartonshire, Wiltshire, Worcestershire, York. Examples of errors found and fixed: North Yorkshire's frequency was fortnightly but the council runs every 4 weeks; North Somerset had four stops on the wrong day; Hillingdon's alternating-week stops had the wrong frequency; Suffolk had nine wrong stop types; Staffordshire's scraper read only the first of two route-listing pages, so 42 stops were missing; East Riding matched four venues to the wrong schedules.
* **Start dates re-derived from the council's own dated source, but other fields not yet independently reconciled:** Angus, Bedford, Derbyshire, Fife, Highland (also 82 corrected days), Shropshire, Stirling, The Scottish Borders. Other councils whose scripts already read real visit dates: Bath and North East Somerset, Carmarthenshire, East Ayrshire, Lancashire, Leicestershire, Orkney Islands, Perth and Kinross, South Ayrshire, Walsall, Warwickshire.
* **Repeat dates still need checking:** Several services originally had an assumed starting week. Some have since been updated using dated council sources, but Norfolk's and Lincolnshire's repeat weeks still need confirmation. See the [audit checkpoint](accuracy-audit-checkpoint.md) and individual working reports rather than assuming that a weekday match proves a real visit date.
* **Somerset:** Start and end dates come from the timetable's listed visits. The current council PDF was checked against the archive on 18 December and was identical. The dataset uses the current four-week cycle, or the next one after it ends.
* **Known gaps:** Some Staffordshire stops still need coordinates; Angus route labels for Van 1 Monday and Van 2 Wednesday/Thursday are wrong in the CSV; Flintshire's source is a May 2023 snapshot whose current validity is unconfirmed; Shetland times are council-given for only about 15 stops; Libraries NI has 8 stops in the Republic of Ireland.
