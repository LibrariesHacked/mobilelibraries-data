# Accuracy audit checkpoint: 18 December 2026

This is an unfinished checkpoint, not an assurance of data accuracy or suitability for government use. The council data and scraper changes require independent source review.

## Validation

Before national rerouting, the focused Cornwall, start-date and routing tests passed (15 tests). Cornwall's four route-link issues were fixed; 61 route-trip relationship issues remained in Essex, LibrariesNI, Norfolk and Nottinghamshire. These are historical results; see the later validation below. Structural checks do not establish factual accuracy or the phase of a recurring schedule.

Cornwall's six live timetable files matched the archived documents, and replaying their parser produced the same 144 non-location schedule rows as the council CSV. The council's [mobile library page](https://www.cornwall.gov.uk/libraries-museums-and-archives/libraries/mobile-library/) says the Marshgate stop moved to Otterham and St Juliot Hall. Its coordinates and postcode now use the named [OpenStreetMap hall](https://www.openstreetmap.org/way/1183707894), not the old Marshgate pin. This is a mapped landmark, not confirmation of the vehicle's exact stopping point; the notice does not specify when the move took effect, so the historical start date at the new location remains uncertain. The Cornwall scraper now downloads dated sources afresh and refuses changed timetable links or date ranges until its parser is reviewed.

On 18 December, routes were regenerated using a local OSRM car-profile engine and Geofabrik's Britain and Ireland OpenStreetMap extract, timestamped `2026-12-17T21:20:51Z`. The downloaded extract matched Geofabrik's published MD5. After updating locations and rebuilding affected councils, the combined outputs contain 1,082 route lines and 6,232 legs.

The generator omitted 143 groups: 4 with missing coordinates, 50 with long estimated travel times, and 89 with other issues. See [the national omission report](../data/uk_mobile_library_route_omissions.csv); the corresponding stops remain in the data. A routing estimate or a threshold is not proof of a location or timetable error.

Full validation passed for 8,559 stop records and all generated route legs on 18 December. The expiry check found 53 Peterborough, 45 Neath Port Talbot and 38 Pembrokeshire records past their listed end dates. Other records in those services and in Perth and Kinross and Somerset end within 30 days. A blank end date cannot be checked for expiry.

On 18 December, Fife and the Scottish Borders were updated to their council-published 2027 timetables. By request, those records replace the remaining 2026 visits rather than showing both periods. Six of seven initially unmatched stops have named-place, street or settlement estimates from OpenStreetMap. Cacraside now has a broad Buccleuch locality estimate; the stop itself remains unconfirmed. Some routes are omitted until locations or timetable conflicts are checked.

The old manual pins and their copied cache entries have been removed. A first pass replaced 50 of the 161 affected records with council or OpenStreetMap locations. A further 40 previously unlocated records received named-place, street or settlement estimates, including 25 in Staffordshire. Somerset's Hawthorn Bungalows now uses the centre of its council-published postcode.

Of the 125 records that still lacked coordinates at the next checkpoint, 116 now have an approximate location. Angus Council confirms that Muirfield Primary School has a nursery; the school map point is used as an estimate for the nursery stop, whose exact position is not confirmed. Conachar Court in Perth is a probable match for the timetable's Connacher Court and uses a postcode centroid; Long Meadows uses the mapped Longmeadows street. Hawthorn Hill, Truscott House and Cacraside use broad locality estimates pending confirmation. Many locations are approximate areas rather than identified stopping places; for example, the Glen Clova estimate is 13.2 km, and the Forfar campus estimate is 7.6 km. These distances are guides, not guaranteed limits. The source and reason for each new estimate are recorded in [`geocache/stops_reference.json`](../geocache/stops_reference.json). Council locations are preferred to rough estimates; a stop-specific override can take precedence only when a named reviewer records what they checked. There are currently no reviewed overrides.

Some older records also have location sources that disagree by hundreds of kilometres. These are marked `unverified_coordinates` in the accuracy file and need source review; the large distance shows the disagreement, not which source is correct.

**Midlothian needs confirmation:** the council's map and timetable disagree about the time of Whitehill, and the map point near Dalkeith is about 7.6 km from the recorded Rosewell community. The map point is retained as an 8 km estimate pending confirmation; the route checks also flag a detour near this stop. The map lists Woodburn Community Hub on a different day and week from the timetable, so that point is also an estimate. Other council map estimates have their differences recorded in the source notes.

**Nine records remain without coordinates:** six are private Highland house calls, which have not been geocoded, and three are public records without a sufficiently reliable match: Highland's Comm Box, Hawthorne House in Wham, County Durham, and Yorkshire Gateway in North Yorkshire. Ask the services for clarification rather than treating an unrelated place with a similar name as a match.

The `Private` label also covers venues such as schools, not only individual house calls. There are 419 other records marked `Private` with coordinates. Before publication, review what each label means and whether publishing its location and route could identify an individual.

Somerset's timetable lists a change in its four-week cycle. The dataset uses the current cycle for each route, or the next one once that cycle has ended. Route D has its last 2026 visit on 18 December and must be refreshed on 19 December. The council's current PDF was downloaded on 18 December using its normal redirect cookies and matched the archive byte for byte.

To roll Somerset's dates forward using the archived PDF, run `python scripts/somerset.py --refresh-archived-schedule` on 19 December, then rebuild and check Somerset routes and national outputs. The command stops if stop identities or times no longer match. It does not check for a later change to the live PDF. Fife and Borders scrapers use the archived 2027 source URLs and must be reviewed when newer timetables are published.

Peterborough's live table was compared with the archive again on 18 December and was unchanged. Do not extend expired visits without a published source. Pembrokeshire's published timetable includes a visit moved to Monday 21 December; six separate one-day records now represent that visit. The live Pembrokeshire and Neath Port Talbot route timetables matched their archives on 18 December, but no later timetable was found. End dates now follow each route's last listed date rather than the last date for the whole service. Neath Port Talbot's detailed Week 1 page lists a 18 December visit that its overview omits; ask the council to confirm it.

On 18 December, the Perth and Kinross page still listed nine records in the dataset ending on 24 December. There is no 2027 Week Three Thursday table on the page. Some of those stops appear on different days, vehicles or weeks in the published 2027 tables; the old records should not be extended or assumed to continue on their old routes. This is a targeted schedule check, not a complete service or location audit.

**Angus schedule reconciliation:** On 18 December, the current [ANGUSalive timetable](https://angusalive.scot/wp-content/uploads/2026/10/Mobile-Library-Timetable-Aut-2026-Spring-2027-.pdf) matched the archived PDF by SHA-256. Comparing the archived table positions and dates with the CSV exposed 50 incorrect Week 1/Week 2 route labels. They have been corrected without changing locations; all 122 records now have the source's last listed visit as `end`, and 91 include a published `no run` date in `exceptions`. The PDF also describes term-time-only stops and alternative holiday venues. Those stop-specific holiday arrangements have not been fully encoded or verified; locations, access types, all stop names and the whole service still need review.

The plausibility report contains 253 review flags: 215 detour/reversal, 22 postcode-coordinate mismatch and 16 long-leg flags. Detour checks include stop groups omitted from routing. Gaps may include breaks, refuelling or other activities; the checks do not infer that any occurred. These flags and the omissions require source-based investigation; passing validation does not establish route identity, exact vehicle paths, actual visit dates, or stop accuracy.

## To do

Immediate follow-up:

1. On 19 December, run the Somerset archived-schedule refresh above and rebuild its routes and national files.
2. Check for new timetables for Peterborough, Neath Port Talbot and Pembrokeshire; review the nine Perth and Kinross records still ending in 2026. Do not invent dates.
3. Seek council clarification for the remaining unlocated records and review omitted routes. Check broad map estimates with the councils where possible, starting with the Midlothian conflicts.
4. The documentation site and latest data changes are not yet published. Merge and deploy the site, configure the `data` DNS CNAME, and enable HTTPS once GitHub provides a certificate.

Longer-term audit:

1. Review the [council reports](audit-reports/2026-12-17/) and the scraper and CSV changes against dated source material, one council at a time. Reports are unverified working notes, not proof. Verify that each scraper reproduces its CSV, including the correct schedule phase. A matching weekday alone is not evidence of a real visit date.
2. Resolve known uncertainties: Norfolk has nominal and historically inferred phases; Lincolnshire has unresolved Thursday phases and missing holiday exceptions; Northumberland has postcode mismatches. Review source conflicts in Kent and Essex, the LibrariesNI rota interpretation, and the historical start of Cornwall's moved stop.
3. Check other moved or additional visits, including Cornwall visits that the standard recurrence may not capture. Review the approximate locations assigned to previously unlocated stops, including those in Staffordshire.
4. Investigate the omission and plausibility reports against council sources, fix the responsible scrapers and stop records where evidence supports a correction, then regenerate affected routes and national outputs. The car-profile route is an estimate, not evidence that a mobile library can or does use that road.
5. Continue source reconciliation for remaining councils, verify `services.csv` and service statuses against dated evidence, and seek council verification where public evidence is insufficient. Review GIS provenance, location confidence and the licensing of derived geographic data.

The archived Norfolk notice is an excerpt, not a complete captured page; verify it independently. Client API key values were redacted from newly archived Cheshire East, Essex and Nottinghamshire HTML; the timetable content was retained.
