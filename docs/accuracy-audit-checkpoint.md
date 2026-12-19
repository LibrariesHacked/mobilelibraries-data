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
- [x] Merge PR #97.
- [x] Run the available authority refreshes and rebuild national stops and
  routes. Retain the previous files when a refresh fails.
- [x] Check the national rebuild: schema validation, route verification and a
  repeatable derived-file rebuild pass. The refresh is not yet a complete
  source-assurance audit.
- [x] Repair the Cambridgeshire, Cheshire West and Chester, Lancashire and
  Flintshire fallback datasets. Preserve their preceding datasets and index
  unmatched historical stops; name mismatches alone do not prove a closure.
- [x] Publish Flintshire's 18 council-listed Connects-supported stops with
  explicit partial-coverage warnings. School visits remain unlisted.
- [x] Refresh Highland from the available sources, retaining the previous
  dataset historically and recording assumed times and inferred dates.
- [x] Add Eilean Siar's dated area schedules with assumed hours, clearly
  distinguishing them from individual stops.
- [x] Allow a 20-minute routing estimate tolerance; restore eligible routes.

## Remaining work

1. [x] Complete the final build, validation, route verification and tests:
   nine national outputs reproduced byte-for-byte; validation and route
   verification passed for all 55 datasets; 141 offline tests passed.
2. [x] Review release counts, source reports, historical snapshots and
   house-call handling; scan changed text for common credential patterns.
   These targeted checks are not an exhaustive source or security audit.
3. [ ] Update and merge the release PR, then perform the agreed full run and
   audit after the merge.

## Known release caveats

- Ceredigion, Isle of Anglesey, Sandwell and Wakefield are recorded as
  active but have no stop dataset. A missing dataset does not mean zero
  stops; public stop details have not been established for all four.
- Flintshire omits school visits and Highland omits Dingwall's unlisted stops.
  Eilean Siar represents service areas, not individual stops.
- Some Highland and all Eilean Siar hours are assumed; one Highland date phase
  and Eilean Siar's split-day order are inferred. See dated source reports and
  registry notes. Source schedules ending in 2026 must not be extrapolated.
- The expired, undated and unlocated record counts below are material limits
  on current coverage. The datasets are not an official or complete census.

## Refresh and audit findings (19 December 2026)

- The national dataset contains 8,581 **schedule records** across 55
  authority datasets, including 24 Eilean Siar area schedules; these are not
  8,581 distinct stops. All records have a start
  date and none has a start year of 2019 or earlier; this does not establish
  that every retained source or recurrence is current.
- 577 records have passed their stated end dates: Highland 412, Peterborough
  53, Neath Port Talbot 46, Pembrokeshire 45 and Eilean Siar 21. Another
  4,543 have no end date, so expiry
  cannot be determined from those records alone.
- 492 records lack coordinates. A further 462 have coordinates whose
  source remains to be reviewed. These are record counts, not counts of
  distinct locations.
- There are 326 omitted routes, including 229 with at least one unlocated
  stop. Omitted routes are not absent stops.
- Two retained source time ranges need checking: Derbyshire's Bamford,
  Angler's Rest (11:30–00:30), and Shropshire's Woore, Kenrick Close
  (13:40–13:05). Validation reports these as warnings.
- Cambridgeshire's API token is no longer hard-coded; live refresh now needs
  `CAMBRIDGESHIRE_ACCESS_TOKEN`. A token existed in repository history and
  should be reviewed with its provider. Credentials were redacted from two
  archived pages; the page archives are therefore not byte-for-byte originals.
- Angus: all published table rows were rechecked; four stops with decimal
  time separators had been missed and were restored, giving 126 schedule
  records. One of the four has no sourced coordinates. Two source names have
  missing closing parentheses; punctuation was repaired without changing
  their identity.
- Wiltshire: the council's archived Castle Keep point has an out-of-bounds
  northing. The two schedule records are retained without coordinates until a
  defensible location is sourced; the invalid cached point was removed.
- Shropshire: the new source contains 232 features, matching the council's
  feature count. The preceding 233-feature archive is preserved separately.
  The new source replaces Valeswood's Woodside with The Croft and no longer
  lists Selley Hall Farm.
- Norfolk: the source gives Garden Close, Briston an incomplete postcode
  (`NR24 2`); the stop and its council coordinates remain, but the incomplete
  postcode is not published as a full postcode.

- North Lincolnshire: all 110 active map features were retained; the dated
  source-issues report flags conflicting popup dates and identically named
  points. The council's closure notice takes precedence.
- Leicestershire: the 2027 sources produced 254 route/community/stop
  identities; 29 schedule records have no sourced coordinates.
- Derbyshire: 181 route/community/stop identities were retained; review the
  13 dated source issues, including published weekday and time conflicts.
- Cambridgeshire: 387 published API entries were refreshed. Four pairs have
  conflicting coordinates under the same name; route and arrival time now
  distinguish the eight source records in the dated source-issues report.
- Lancashire: the council map explicitly uses its `KnownVisit` field to
  calculate a rolling 21-day cycle, and labels suspended stops as such. Of
  498 source features, 95 are suspended and one further feature is excluded
  by the map's home-library filter, leaving 402 active public records. The
  archived map configuration, source count and source-issues report document
  the filtering and conflicting road names.
- Norfolk: 939 timetable rows were refreshed from all 81 PDFs. One invalid map
  point used sourced geocoding instead; the report lists 29 map-only and 16
  timetable-only identities for review.
- Somerset: 112 records were refreshed using the 2027 cycle after correcting
  the verified SharePoint PDF download link.
- Cheshire West and Chester: the published cycle crosses December 2026 and
  January 2027. All 72 records were refreshed using the listed dates and
  closures; their end dates reflect the final published visit.
- Flintshire: 18 staff-supported stops from the council's Connects page are
  published on three-week routes anchored to its January 2027 resumption
  dates. The source also mentions school visits but does not list them, so
  coverage remains incomplete. Three stops lack sourced coordinates and all
  three routes are omitted from route geometry. The superseded 45-record 2023
  dataset is preserved in the historical archive, not counted as current.
- Historical snapshots of the previous Cambridgeshire, Cheshire West and
  Chester, and Lancashire datasets are also preserved under their respective
  `raw/*/historical/` directories. Unmatched names are indexed in
  `history/historical_mobile_stops.csv`; they may reflect renaming rather
  than actual stop closures. The snapshots retain all original fields.
- Highland: 543 schedule records were refreshed from the archived sources.
  Dingwall publishes areas but not stops; 35 Invergordon stop names use
  assumed 09:00–17:00 hours and unspecified locations. Other missing times
  also use assumed hours. Skye's Thursday dates are inferred from the
  listed Monday weeks. The source-issues report flags these assumptions and
  excluded conflicting source dates. The previous 469 records are archived;
  460 exact-name location matches remain pending source review.
- Eilean Siar: all four 2026 Lewis and Harris and Uist calendars are archived.
  The July–December calendar yields 24 schedules for 22 broad areas, not
  individual stops. Hours are assumed as 09:00–17:00; split days use
  09:00–13:00 and 13:00–17:00 with the upper colour assumed first.
  Locations are unknown. January–June area schedules are archived separately.
- Carmarthenshire: the corrected index yielded 60 stop pages. The refresh
  produced 57 schedule records; five stops have no listed visit dates and
  remain in the unscheduled archive. One repeated source date is flagged.
- Essex: four map features were absent from the linked timetables: Pebmarsh
  Kings Head, Terling School Green, Great Waltham Scouts Hut (Blossom Way),
  and Village Stores, Messing. Check whether they remain served.
- Libraries NI: the Fermanagh timetable says its stops are covered by Tyrone
  and separately describes an interim Enniskillen service. The interim
  Cornagrade Road stop is not in the refreshed stop file. The archived page
  contains differing service notices, so its dates and current hours need
  confirmation before adding a recurrence.

The refresh ran, but coverage and source assurance remain incomplete. The
outputs must not yet be presented as complete or fully current.
