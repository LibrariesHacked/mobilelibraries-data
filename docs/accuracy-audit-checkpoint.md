# Data accuracy: checklist

Work through this list in order. Update each item when it is complete rather
than repeating completed investigations.

## Completed preparation

- [x] Implement the shared sourced location process: reviewed overrides first,
  then matched council coordinates, open data and documented cached
  locations. Retain stops when a location cannot be sourced.
- [x] Prepare Somerset to select the current or next published cycle; the next
  cycle is the 2027 timetable.
- [x] Archive the three Leicestershire 2027 timetables and update the parser
  for all 34 routes, including listed moved visits.
- [x] Archive and parse all 81 Norfolk route PDFs. The parser reports
  timetable/map identity differences for review after the refresh; the
  archived map comparison found 29 map-only and 16 timetable-only identities.
- [x] Prepare Derbyshire's 2027 timetable parser to retain listed stops and
  dates and report questionable source rows. Its source-issues report must
  be reviewed after the refresh.
- [x] Add coverage and timetable-expiry warnings to validation.
- [x] Prepare North Lincolnshire from its active council map and popup dates,
  flagging contradictory dates and identically named features with different
  points. Review its source-issues report after refresh.
- [x] Verify preparation: 111 offline tests, dataset validation, route
  verification and a reproducible derived-file rebuild passed. The rebuild
  used existing stop data and did not refresh stops or routes.

## Remaining work

1. [ ] **Update and merge PR #97.**
2. [ ] **Run the refresh.** Refresh the available authorities, preserve stops,
   record coordinate sources and flag any sources that need manual attention.
   Rebuild routes and national outputs.
3. [ ] **Audit the results.** Check service coverage, stop identities and
   counts, location sources and accuracy, timetable warnings, and route
   omissions. Document unresolved gaps, including the five active services
   currently without stop datasets.

**Set aside:** Flintshire remains pending a complete current timetable.

The existing outputs have not yet been refreshed using the prepared scripts
and should not be presented as fully source-assured.
