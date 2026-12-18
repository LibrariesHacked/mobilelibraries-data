# Accuracy audit checkpoint: 17 December 2026

This is an unfinished checkpoint, not an assurance of data accuracy or suitability for government use. The council data and scraper changes require independent source review.

## Validation

On 18 December, the focused Cornwall, start-date and routing tests passed (15 tests). Cornwall's four route-link issues were fixed; 61 route-trip relationship issues remained in Essex, LibrariesNI, Norfolk and Nottinghamshire. Full validation also warned that Peterborough and Somerset timetables had past end dates. Structural checks do not establish factual accuracy or the phase of a recurring schedule.

Cornwall's six live timetable files matched the archived documents, and replaying their parser produced the same 144 non-location schedule rows as the council CSV. The council's [mobile library page](https://www.cornwall.gov.uk/libraries-museums-and-archives/libraries/mobile-library/) says the Marshgate stop moved to Otterham and St Juliot Hall. Its coordinates and postcode now use the named [OpenStreetMap hall](https://www.openstreetmap.org/way/1183707894), not the old Marshgate pin. This is a mapped landmark, not confirmation of the vehicle's exact stopping point; the notice does not specify when the move took effect, so the historical start date at the new location remains uncertain. The Cornwall scraper now downloads dated sources afresh and refuses changed timetable links or date ranges until its parser is reviewed.

On 18 December, all authority routes were regenerated using a local OSRM car-profile engine and Geofabrik's Britain and Ireland OpenStreetMap extract, timestamped `2026-12-17T21:20:51Z`. The downloaded extract matched Geofabrik's published MD5. The corrected leg-boundary calculation replaced the older geometries. The combined outputs contain 1,067 route lines and 6,152 legs. They match the authority outputs, and rebuilding the national files was byte-for-byte idempotent.

The generator omitted 157 groups: 56 with a large estimated driving-time conflict, 48 with overlapping or simultaneous distant stops, 18 East Riding groups without source vehicle identities, 15 with missing coordinates, 18 with conflicting weekdays or recurrences, and two with road snaps over 1 km away. See [the national omission report](../data/uk_mobile_library_route_omissions.csv); the corresponding stops remain in the data. A routing estimate or a threshold is not proof of a location or timetable error.

Full validation passed for 8,552 stops and all generated route legs, with expired-timetable warnings for Peterborough and Somerset. The plausibility report still contains 259 review flags: 217 detour/reversal, 25 postcode-coordinate mismatch and 17 long-leg flags. Detour checks include stop groups omitted from routing. These flags and the omissions require source-based investigation; passing validation does not establish route identity, exact vehicle paths, actual visit dates, or stop accuracy.

## To do

1. Review the [council reports](audit-reports/2026-12-17/) and the scraper and CSV changes against dated source material, one council at a time. Reports are unverified working notes, not proof. Verify that each scraper reproduces its CSV, including the correct schedule phase. A matching weekday alone is not evidence of a real visit date.
2. Resolve known uncertainties: Norfolk has nominal and historically inferred phases; Lincolnshire has unresolved Thursday phases and missing holiday exceptions; Northumberland has postcode mismatches. Review source conflicts in Kent and Essex, the LibrariesNI rota interpretation, and the historical start of Cornwall's moved stop.
3. Check visits that the recurrence model cannot express, including moved or additional Pembrokeshire and Cornwall visits. Check newly added stops without coordinates, including the 42 Staffordshire stops previously added.
4. Investigate the omission and plausibility reports against council sources, fix the responsible scrapers and stop records where evidence supports a correction, then regenerate affected routes and national outputs. The car-profile route is an estimate, not evidence that a mobile library can or does use that road.
5. Continue source reconciliation for remaining councils, verify `services.csv` and service statuses against dated evidence, and seek council verification where public evidence is insufficient. Review GIS provenance, location confidence and the licensing of derived geographic data.

The archived Norfolk notice is an excerpt, not a complete captured page; verify it independently. Client API key values were redacted from newly archived Cheshire East, Essex and Nottinghamshire HTML; the timetable content was retained.
