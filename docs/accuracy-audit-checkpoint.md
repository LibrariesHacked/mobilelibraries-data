# Accuracy audit checkpoint: 17 December 2026

This is an unfinished checkpoint, not an assurance of data accuracy or suitability for government use. The council data and scraper changes require independent source review. National combined files, summaries and some routes have not been rebuilt from the latest council files and must not be treated as consistent with them.

## Validation

The focused start-date and routing tests passed (9 tests), and the twelve changed scrapers compiled. `scripts/validate.py` failed with 65 route-trip relationship issues after the latest council changes; it also warned that Peterborough and Somerset timetables had past end dates. Structural checks do not establish factual accuracy or the phase of a recurring schedule.

## To do

1. Review the [council reports](audit-reports/2026-12-17/) and the scraper and CSV changes against dated source material, one council at a time. Reports are unverified working notes, not proof. Verify that each scraper reproduces its CSV, including the correct schedule phase. A matching weekday alone is not evidence of a real visit date.
2. Resolve known uncertainties: Norfolk has nominal and historically inferred phases; Lincolnshire has unresolved Thursday phases and missing holiday exceptions; Northumberland has postcode mismatches; Cornwall has stale addresses and a known misplaced location. Review source conflicts in Kent and Essex and the LibrariesNI rota interpretation.
3. Check visits that the recurrence model cannot express, including moved or additional Pembrokeshire and Cornwall visits. Check newly added stops without coordinates, including the 42 Staffordshire stops previously added.
4. Once the council data is reviewed, repair affected route files and rerun validation. Rebuild combined outputs and summaries, run focused tests, and check rebuild idempotence. Force-routing can change results from the live routing service and should be used only when justified.
5. Continue source reconciliation for remaining councils, verify `services.csv` and service statuses against dated evidence, and seek council verification where public evidence is insufficient. Review GIS provenance, location confidence and the licensing of derived geographic data.

The archived Norfolk notice is an excerpt, not a complete captured page; verify it independently. Client API key values were redacted from newly archived Cheshire East, Essex and Nottinghamshire HTML; the timetable content was retained.
