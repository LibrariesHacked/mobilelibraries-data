# Accuracy audit checkpoint: 17 December 2026

This is an unfinished checkpoint, not an assurance of data accuracy or suitability for government use. The council data and scraper changes require independent source review. National combined files, summaries and some routes have not been rebuilt from the latest council files and must not be treated as consistent with them.

## Validation

On 18 December, the focused Cornwall, start-date and routing tests passed (15 tests). Cornwall's four route-link issues were fixed; 61 route-trip relationship issues remained in Essex, LibrariesNI, Norfolk and Nottinghamshire. Full validation also warned that Peterborough and Somerset timetables had past end dates. Structural checks do not establish factual accuracy or the phase of a recurring schedule.

Cornwall's six live timetable files matched the archived documents, and replaying their parser produced the same 144 non-location schedule rows as the council CSV. The council's [mobile library page](https://www.cornwall.gov.uk/libraries-museums-and-archives/libraries/mobile-library/) says the Marshgate stop moved to Otterham and St Juliot Hall. Its coordinates and postcode now use the named [OpenStreetMap hall](https://www.openstreetmap.org/way/1183707894), not the old Marshgate pin. This is a mapped landmark, not confirmation of the vehicle's exact stopping point; the notice does not specify when the move took effect, so the historical start date at the new location remains uncertain. The Cornwall scraper now downloads dated sources afresh and refuses changed timetable links or date ranges until its parser is reviewed.

OSRM route leg boundaries were calculated incorrectly in earlier route files. The routing script has been fixed and the affected Cornwall Week 3 Wednesday route regenerated, but other cached OSRM route geometries and leg lines need assessment and, where necessary, regeneration. A route-link check alone will not detect this geometry error.

## To do

1. Review the [council reports](audit-reports/2026-12-17/) and the scraper and CSV changes against dated source material, one council at a time. Reports are unverified working notes, not proof. Verify that each scraper reproduces its CSV, including the correct schedule phase. A matching weekday alone is not evidence of a real visit date.
2. Resolve known uncertainties: Norfolk has nominal and historically inferred phases; Lincolnshire has unresolved Thursday phases and missing holiday exceptions; Northumberland has postcode mismatches. Review source conflicts in Kent and Essex, the LibrariesNI rota interpretation, and the historical start of Cornwall's moved stop.
3. Check visits that the recurrence model cannot express, including moved or additional Pembrokeshire and Cornwall visits. Check newly added stops without coordinates, including the 42 Staffordshire stops previously added.
4. Once the council data is reviewed, repair affected route files and rerun validation. Assess existing OSRM leg geometries for the boundary bug before rebuilding combined outputs and summaries. Run focused tests and check rebuild idempotence. Force-routing can change results from the live routing service and should be used only when justified.
5. Continue source reconciliation for remaining councils, verify `services.csv` and service statuses against dated evidence, and seek council verification where public evidence is insufficient. Review GIS provenance, location confidence and the licensing of derived geographic data.

The archived Norfolk notice is an excerpt, not a complete captured page; verify it independently. Client API key values were redacted from newly archived Cheshire East, Essex and Nottinghamshire HTML; the timetable content was retained.
