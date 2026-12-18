# Accuracy audit checkpoint: 18 December 2026

This is an unfinished checkpoint, not an assurance of data accuracy or suitability for government use. The council data and scraper changes require independent source review.

## Validation

Before national rerouting, the focused Cornwall, start-date and routing tests passed (15 tests). Cornwall's four route-link issues were fixed; 61 route-trip relationship issues remained in Essex, LibrariesNI, Norfolk and Nottinghamshire. These are historical results; see the later validation below. Structural checks do not establish factual accuracy or the phase of a recurring schedule.

Cornwall's six live timetable files matched the archived documents, and replaying their parser produced the same 144 non-location schedule rows as the council CSV. The council's [mobile library page](https://www.cornwall.gov.uk/libraries-museums-and-archives/libraries/mobile-library/) says the Marshgate stop moved to Otterham and St Juliot Hall. Its coordinates and postcode now use the named [OpenStreetMap hall](https://www.openstreetmap.org/way/1183707894), not the old Marshgate pin. This is a mapped landmark, not confirmation of the vehicle's exact stopping point; the notice does not specify when the move took effect, so the historical start date at the new location remains uncertain. The Cornwall scraper now downloads dated sources afresh and refuses changed timetable links or date ranges until its parser is reviewed.

On 18 December, routes were regenerated using a local OSRM car-profile engine and Geofabrik's Britain and Ireland OpenStreetMap extract, timestamped `2026-12-17T21:20:51Z`. The downloaded extract matched Geofabrik's published MD5. The combined outputs now contain 1,011 route lines and 5,859 legs.

The generator omitted 213 groups, including 83 with missing coordinates. See [the national omission report](../data/uk_mobile_library_route_omissions.csv); the corresponding stops remain in the data. A routing estimate or a threshold is not proof of a location or timetable error.

Full validation passed for 8,553 stops and all generated route legs on 18 December. The corrected expiry check found 53 Peterborough stop records past their listed end dates; the live timetable matched the archived schedules. Records in Neath Port Talbot, Pembrokeshire, Perth and Kinross, Peterborough and Somerset end within 30 days. A blank end date cannot be checked for expiry.

On 18 December, Fife and the Scottish Borders were updated to their council-published 2027 timetables. By request, those records replace the remaining 2026 visits rather than showing both periods. Six of seven initially unmatched stops now have named-place, street or settlement estimates from OpenStreetMap. Cacraside in the Scottish Borders remains without coordinates. Some routes are omitted until locations or timetable conflicts are checked.

The old manual pins and their copied cache entries have been removed. Of 161 stop records that had used those pins, 33 now use named and timed points from the archived Midlothian council map, and 17 use named OpenStreetMap places, streets or settlements. The other 111 records (108 distinct stop names and communities) are listed without coordinates until a reliable match is found. Across the whole dataset, 166 stop records have no coordinates. Council locations are preferred to rough estimates; a new stop-specific override can take precedence only when a named reviewer records what they checked.

Somerset's archived timetable lists a change in its four-week cycle. The dataset now uses the current cycle for each route, or the next one once that cycle has ended. Route D has its last 2026 visit on 18 December and must be refreshed on 19 December. The council's page still links the same document, but the PDF download returned HTTP 401 on 18 December, so its live contents could not be compared with the archive.

To roll Somerset's dates forward using the archived PDF, run `python scripts/somerset.py --refresh-archived-schedule`, then rebuild and check Somerset routes and national outputs. This does not check the live council source; review it separately when accessible. The command stops if stop identities or times no longer match. Fife and Borders scrapers use the archived 2027 source URLs and must be reviewed when newer timetables are published.

The plausibility report contains 248 review flags: 211 detour/reversal, 22 postcode-coordinate mismatch and 15 long-leg flags. Detour checks include stop groups omitted from routing. These flags and the omissions require source-based investigation; passing validation does not establish route identity, exact vehicle paths, actual visit dates, or stop accuracy.

## To do

Immediate follow-up:

1. On 19 December, run the Somerset archived-schedule refresh above, rebuild its routes and national files, and check the council PDF when access is restored.
2. Check for new timetables for Peterborough, Neath Port Talbot and Pembrokeshire; review the nine Perth and Kinross records still ending in 2026. Do not invent dates.
3. Find source-backed locations for the 166 unlocated records, including Cacraside, and review omitted routes. Check the six new Fife and Borders map estimates with the councils where possible.
4. The documentation site and latest data changes are not yet published. Merge and deploy the site, configure the `data` DNS CNAME, and enable HTTPS once GitHub provides a certificate.

Longer-term audit:

1. Review the [council reports](audit-reports/2026-12-17/) and the scraper and CSV changes against dated source material, one council at a time. Reports are unverified working notes, not proof. Verify that each scraper reproduces its CSV, including the correct schedule phase. A matching weekday alone is not evidence of a real visit date.
2. Resolve known uncertainties: Norfolk has nominal and historically inferred phases; Lincolnshire has unresolved Thursday phases and missing holiday exceptions; Northumberland has postcode mismatches. Review source conflicts in Kent and Essex, the LibrariesNI rota interpretation, and the historical start of Cornwall's moved stop.
3. Check visits that the recurrence model cannot express, including moved or additional Pembrokeshire and Cornwall visits. Check newly added stops without coordinates, including the 42 Staffordshire stops previously added.
4. Investigate the omission and plausibility reports against council sources, fix the responsible scrapers and stop records where evidence supports a correction, then regenerate affected routes and national outputs. The car-profile route is an estimate, not evidence that a mobile library can or does use that road.
5. Continue source reconciliation for remaining councils, verify `services.csv` and service statuses against dated evidence, and seek council verification where public evidence is insufficient. Review GIS provenance, location confidence and the licensing of derived geographic data.

The archived Norfolk notice is an excerpt, not a complete captured page; verify it independently. Client API key values were redacted from newly archived Cheshire East, Essex and Nottinghamshire HTML; the timetable content was retained.
